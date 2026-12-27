from fastapi import FastAPI
from fastapi.responses import FileResponse

from check import check

app = FastAPI()


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/check")
def check_can(name: str = "", barcode: str = ""):
    return check(name[:200], barcode[:50])