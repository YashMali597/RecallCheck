import json
import re

from clean import find_barcodes, valid

with open("recalls.json", encoding="utf-8") as file:
    recalls = json.load(file)

index = {}
for recall in recalls:
    text = recall["product_description"] + " | " + recall["code_info"]
    for code in find_barcodes(text):
        index.setdefault(code, []).append(recall)

print("Barcodes we can look up:", len(index))

while True:
    typed = input("\nBarcode (or press Enter to stop): ")
    if not typed.strip():
        break

    digits = re.sub(r"\D", "", typed)
    if len(digits) < 12 or not valid(digits):
        print("That barcode is not valid. Please retype it.")
        continue

    matches = index.get(digits.zfill(14), [])
    if not matches:
        print("No match found. This does not mean it is safe.")
    for recall in matches:
        print("BARCODE MATCH:", recall["recall_number"], recall["classification"])
        print("  Product:", recall["product_description"])
        print("  Codes:", recall["code_info"])
        print("  Reason:", recall["reason_for_recall"])