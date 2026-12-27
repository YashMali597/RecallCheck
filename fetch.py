import json
import os
from merge import merge
import urllib.parse
import urllib.request
from datetime import date, timedelta

URL = "https://api.fda.gov/food/enforcement.json"

today = date.today()
start = today - timedelta(days=730)


def get_page(skip):
    query = urllib.parse.urlencode({
        "search": f"report_date:[{start:%Y%m%d} TO {today:%Y%m%d}]",
        "sort": "report_date:desc",
        "limit": 1000,
        "skip": skip,
    })
    with urllib.request.urlopen(f"{URL}?{query}", timeout=60) as response:
        return json.load(response)


page = get_page(0)
total = page["meta"]["results"]["total"]
recalls = page["results"]
print("FDA says there are", total)

while len(recalls) < total:
    page = get_page(len(recalls))
    if not page["results"]:
        break
    recalls.extend(page["results"])
    print("Downloaded", len(recalls))

if len(recalls) != total:
    raise SystemExit("Incomplete download. Nothing was saved.")

old = []
if os.path.exists("recalls.json"):
    with open("recalls.json", encoding="utf-8") as file:
        old = json.load(file)

if len(recalls) < len(old) * 0.5:
    print("WARNING: only", len(recalls), "today, but we already had", len(old))
    raise SystemExit("WARNING: far fewer recalls than usual. Please check.")

combined = merge(old, recalls)

with open("recalls_new.json", "w", encoding="utf-8") as file:
    json.dump(combined, file)
os.replace("recalls_new.json", "recalls.json")

print("Had", len(old), "| downloaded", len(recalls), "| now have", len(combined))
