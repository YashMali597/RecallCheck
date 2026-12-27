import json
import urllib.request

url = "https://api.fda.gov/food/enforcementt.json?limit=5"

with urllib.request.urlopen(url, timeout=30) as response:
    print("Status:", response.status)
    data = json.load(response)

for recall in data["results"]:
    print("-" * 40)
    print("Product:", recall["product_description"])
    print("Codes:", recall["code_info"])
    print("Reason:", recall["reason_for_recall"])