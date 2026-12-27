def get_key(recall):
    number = recall.get("recall_number", "").strip()
    if number:
        return number
    return recall["product_description"] + recall["code_info"]


def merge(old, new):
    combined = {}
    for recall in old + new:
        combined[get_key(recall)] = recall
    return list(combined.values())


if __name__ == "__main__":
    old = [
        {"recall_number": "A1", "product_description": "Soup", "code_info": "Lot 5"},
        {"recall_number": "", "product_description": "Cheese", "code_info": "Lot 9"},
    ]
    new = [
        {"recall_number": "A1", "product_description": "Soup", "code_info": "Lot 5, Lot 6"},
        {"recall_number": "B2", "product_description": "Chips", "code_info": "Lot 1"},
        {"recall_number": "", "product_description": "Bread", "code_info": "Lot 3"},
    ]
    for recall in merge(old, new):
        print(recall)