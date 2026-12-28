import csv

from names import find_by_name

with open("test_items.csv", encoding="utf-8-sig", newline="") as file:
    items = list(csv.DictReader(file))

recalled = [item for item in items if item["expected"]]
ordinary = [item for item in items if not item["expected"]]

print("cutoff | caught | false alarms")
for cutoff in [0, 0.5, 0.6, 0.7, 0.8, 0.9]:
    caught = 0
    for item in recalled:
        found = [r.get("recall_number") for score, r in find_by_name(item["name"], cutoff=cutoff)]
        if item["expected"] in found:
            caught += 1

    alarms = 0
    for item in ordinary:
        if find_by_name(item["name"], cutoff=cutoff):
            alarms += 1

    print(f"{cutoff:6} | {caught} of {len(recalled)} | {alarms} of {len(ordinary)}")