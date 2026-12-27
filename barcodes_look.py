import json
import random
import re
from clean import valid

with open("recalls.json", encoding="utf-8") as file:
    recalls = json.load(file)

PLAIN = r"(?<!\d)\d{12,14}(?!\d)"
SPACED = r"(?<!\d)\d(?:[ -]?\d){11,13}(?!\d)"

plain, spaced, none = [], [], []
for recall in recalls:
    text = recall["product_description"] + " | " + recall["code_info"]
    if re.search(PLAIN, text):
        plain.append(text)
    elif re.search(SPACED, text):
        spaced.append(text)
    else:
        none.append(text)

print("Plain barcode:", len(plain))
print("Spaces or dashes:", len(spaced))
print("None found:", len(none))

print("\nFive with spaces or dashes:")
for text in random.sample(spaced, min(5, len(spaced))):
    print("-", re.search(SPACED, text).group())

print("\nFive with none found:")
for text in random.sample(none, min(5, len(none))):
    print("-", text[:200])

real = 0
for text in plain + spaced:
    found = re.findall(PLAIN, text) + re.findall(SPACED, text)
    if any(valid(re.sub(r"\D", "", code)) for code in found):
        real += 1
print("\nPass the check digit:", real, "of", len(plain) + len(spaced))