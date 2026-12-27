import json

with open("recalls.json", encoding="utf-8") as file:
    recalls = json.load(file)

for recall in recalls:
    if not recall.get("recall_number", "").strip():
        print(json.dumps(recall, indent=2))