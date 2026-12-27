import json
from collections import Counter

with open("recalls.json", encoding="utf-8") as file:
    recalls = json.load(file)

ids = [recall.get("recall_number", "") for recall in recalls]
counts = Counter(ids)

print("Total recalls:", len(recalls))
print("Different IDs:", len(counts))
print("Missing IDs:", counts[""])
print("Most repeated:", counts.most_common(3))