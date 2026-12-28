import csv

from names import find_by_name

with open("test_items.csv", encoding="utf-8-sig", newline="") as file:
    for item in csv.DictReader(file):
        if not item["expected"]:
            for score, recall in find_by_name(item["name"], how_many=2):
                print(item["name"], "|", round(score, 2), "|", recall["product_description"][:90])