import re

from clean import find_barcodes, valid
from names import find_by_name, recalls, words

index = {}
for recall in recalls:
    text = recall["product_description"] + " | " + recall["code_info"]
    for code in find_barcodes(text):
        index.setdefault(code, []).append(recall)


def check(name, barcode=""):
    warning = ""
    digits = re.sub(r"\D", "", barcode)

    if len(digits) >= 12 and valid(digits):
        matches = index.get(digits.zfill(14), [])
        if matches:
            return {"result": "BARCODE MATCH", "recalls": matches, "warning": ""}
    elif barcode.strip():
        warning = "That barcode is not valid. Please retype it."

    has_barcode = len(digits) >= 12 and valid(digits)
    if not has_barcode and not words(name):
        return {"result": "NOT CHECKED", "recalls": [],
                "warning": warning or "Please type a product name or a barcode."}
    matches = [recall for score, recall in find_by_name(name)]
    result = "POSSIBLE MATCH" if matches else "NO MATCH FOUND"
    return {"result": result, "recalls": matches, "warning": warning}


if __name__ == "__main__":
    cans = [
        ("Mints", "850008160790"),
        ("Peppermint mints", "850008160780"),
        ("PB cookies", ""),
        ("Zebra juice", ""),
    ]
    for name, barcode in cans:
        answer = check(name, barcode)
        print("\n" + name, "->", answer["result"], answer["warning"])
        for recall in answer["recalls"][:3]:
            print("   ", recall["product_description"][:80])