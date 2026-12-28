import csv

from names import find_by_name

caught, missed, quiet, false_alarms = [], [], [], []

with open("test_items.csv", encoding="utf-8-sig", newline="") as file:
    for row in csv.DictReader(file):
        name = row["name"].strip()
        expected = row["expected"].strip()
        found = [recall.get("recall_number") for score, recall in find_by_name(name)]

        if expected and expected in found:
            caught.append(name)
        elif expected:
            missed.append(name)
        elif found:
            false_alarms.append(name)
        else:
            quiet.append(name)

print("Recalled items caught:", len(caught), "of", len(caught) + len(missed))
print("Ordinary items with a false alarm:", len(false_alarms), "of", len(false_alarms) + len(quiet))
print("Missed:", missed)
print("False alarms:", false_alarms)