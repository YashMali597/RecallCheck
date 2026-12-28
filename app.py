import logging
import time
import uuid
from datetime import date, datetime
from typing import Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from check import check
from names import recalls
import store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("recallcheck")

COOKIE = "session"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
DATABASE_DOWN = "Staff features are unavailable right now. Recall checks still work."

app = FastAPI()


@app.middleware("http")
async def write_log(request: Request, call_next):
    request_id = uuid.uuid4().hex[:8]
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        ms = round((time.perf_counter() - start) * 1000)
        log.info("id=%s %s %s status=%s ms=%s", request_id, request.method, request.url.path, status, ms)


@app.exception_handler(psycopg.Error)
def database_down(request: Request, error: psycopg.Error):
    # Log only the type: the full message can contain the database address.
    log.error("database problem: %s", type(error).__name__)
    return JSONResponse({"detail": DATABASE_DOWN}, 503)


def send_file(name, status=200):
    # no-cache: phones must ask for the newest version of each file.
    return FileResponse(name, status_code=status, headers={"Cache-Control": "no-cache"})


@app.get("/")
def home():
    return send_file("index.html")


@app.get("/signin")
def signin_page():
    return send_file("signin.html")


@app.get("/style.css")
def style():
    return send_file("style.css")


@app.get("/common.js")
def common_script():
    return send_file("common.js")


@app.get("/check")
def check_can(name: str = "", barcode: str = ""):
    return check(name[:200], barcode[:50])


@app.get("/health")
def health():
    newest = max(recall["report_date"] for recall in recalls)
    newest = datetime.strptime(newest, "%Y%m%d").date()
    days_old = (date.today() - newest).days
    return {
        "recalls": len(recalls),
        "newest_recall": newest.isoformat(),
        "days_old": days_old,
        "stale": days_old > 21,
    }


def signed_in(request: Request):
    token = request.cookies.get(COOKIE)
    person = store.who_is(token) if token else None
    if person is None:
        raise HTTPException(401, "Please sign in.")
    return person


def manager_only(person=Depends(signed_in)):
    if person["role"] != "manager":
        raise HTTPException(403, "Only managers can see this.")
    return person


def cookie_rules(request: Request):
    return {"httponly": True, "samesite": "lax", "secure": request.url.hostname not in LOCAL_HOSTS}


class SignIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=200)


@app.post("/signin")
def sign_in(login: SignIn, request: Request):
    try:
        token = store.sign_in(login.name, login.password)
    except store.Blocked:
        raise HTTPException(429, "Too many failed sign-ins for this name. Please wait 15 minutes.")
    if token is None:
        raise HTTPException(401, "Wrong name or password.")
    response = JSONResponse({"signed_in": True})
    response.set_cookie(COOKIE, token, max_age=int(store.SESSION_LENGTH.total_seconds()), **cookie_rules(request))
    return response


@app.post("/signout")
def sign_out(request: Request):
    response = JSONResponse({"signed_out": True})
    token = request.cookies.get(COOKIE)
    if token:
        try:
            store.sign_out(token)
        except psycopg.Error as error:
            log.error("database problem: %s", type(error).__name__)
            response = JSONResponse({"detail": "This device is signed out, but the server could not be "
                                               "updated. The old session ends within 8 hours."}, 503)
    # Always forget the cookie, because pantry phones are often shared.
    response.delete_cookie(COOKIE, **cookie_rules(request))
    return response


@app.get("/me")
def me(person=Depends(signed_in)):
    return person


Choice = Literal["discarded", "kept", "unsure"]


class Decision(BaseModel):
    recall_number: str = Field(min_length=1, max_length=30)
    item: str = Field(min_length=1, max_length=200)
    decision: Choice


@app.post("/decisions")
def record_decision(new: Decision, person=Depends(signed_in)):
    store.save_decision(new.recall_number, new.item, new.decision, person["name"])
    return {"saved": True, "by": person["name"]}


@app.get("/report")
def report(decision: Choice | None = None, person=Depends(manager_only)):
    return [{"when": when, "who": who, "item": item, "decision": choice, "recall": recall}
            for when, who, item, choice, recall in store.recent_decisions(decision)]


def message_page(status, message):
    # Only for our own fixed messages. Never pass in anything a person typed.
    return HTMLResponse(f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>RecallCheck</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <main>
    <h1>{message}</h1>
    <p><a class="button" href="/">Go to the check page</a></p>
  </main>
</body>
</html>""", status)


@app.get("/report-page")
def report_page(request: Request):
    try:
        manager_only(signed_in(request))
    except HTTPException as error:
        if error.status_code == 401:
            return send_file("signin.html", 401)
        return message_page(403, error.detail)
    except psycopg.Error as error:
        log.error("database problem: %s", type(error).__name__)
        return message_page(503, DATABASE_DOWN)
    return send_file("report.html")
