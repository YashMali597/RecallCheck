from datetime import date, datetime
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

from check import check
from names import recalls
import store

app = FastAPI()


@app.get("/")
def home():
    return FileResponse("index.html")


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


def signed_in(login: HTTPBasicCredentials = Depends(HTTPBasic())):
    role = store.find_role(login.username, login.password)
    if role is None:
        raise HTTPException(401, "Wrong name or password", headers={"WWW-Authenticate": "Basic"})
    return {"name": login.username, "role": role}


def manager_only(person=Depends(signed_in)):
    if person["role"] != "manager":
        raise HTTPException(403, "Only managers can see this")
    return person


class Decision(BaseModel):
    recall_number: str = Field(min_length=1, max_length=30)
    item: str = Field(min_length=1, max_length=200)
    decision: Literal["discarded", "kept", "unsure"]


@app.post("/decisions")
def record_decision(new: Decision, person=Depends(signed_in)):
    store.save_decision(new.recall_number, new.item, new.decision, person["name"])
    return {"saved": True, "by": person["name"]}


@app.get("/report")
def report(person=Depends(manager_only)):
    return [{"when": when, "who": who, "item": item, "decision": decision, "recall": recall}
            for when, who, item, decision, recall in store.recent_decisions()]