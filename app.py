from datetime import date, datetime

from fastapi import FastAPI
from fastapi.responses import FileResponse

from check import check
from names import recalls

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