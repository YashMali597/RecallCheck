import random

from clean import find_barcodes
from names import recalls

no_barcode = []
for recall in recalls:
    text = recall["product_description"] + " | " + recall["code_info"]
    if recall.get("recall_number") and not find_barcodes(text):
        no_barcode.append(recall)

random.seed(7)
for recall in random.sample(no_barcode, 10):
    print(recall["recall_number"], "|", recall["product_description"][:150], "\n")