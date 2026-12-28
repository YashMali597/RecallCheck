import json
import math
import re
from collections import Counter
import difflib

SHORT_FORMS = {"pb": "peanut butter"}

with open("recalls.json", encoding="utf-8") as file:
    recalls = json.load(file)


def words(text):
    found = set()
    for word in re.findall(r"[a-z]+", text.lower()):
        for part in SHORT_FORMS.get(word, word).split():
            if len(part) > 3 and part.endswith("s") and not part.endswith("ss"):
                part = part[:-1]
            if len(part) > 2:
                found.add(part)
    return found


recall_words = []
title_words = []
for recall in recalls:
    recall_words.append(words(recall["product_description"] + " " + recall["recalling_firm"]))
    title_words.append(words(recall["product_description"][:80]))



how_often = Counter()
for group in recall_words:
    how_often.update(group)


def weight(word):
    return 1 + math.log(len(recalls) / max(how_often[word], 1))

common_words = [word for word, count in how_often.items() if count >= 3]


def fix_spelling(word):
    if how_often[word] > 0:
        return word
    close = difflib.get_close_matches(word, common_words, n=1, cutoff=0.85)
    return close[0] if close else word

def find_by_name(name, how_many=5, cutoff=0.6):
    wanted = {fix_spelling(word) for word in words(name)}
    if not wanted:
        return []

    full = sum(weight(word) for word in wanted)
    scored = []
    for recall, have, title in zip(recalls, recall_words, title_words):
        anywhere = sum(weight(word) for word in wanted & have) / full
        in_title = sum(weight(word) for word in wanted & title) / full
        score = (anywhere + in_title) / 2
        if anywhere >= 0.5 and score >= cutoff:
            scored.append((score, recall))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[:how_many]


if __name__ == "__main__":
    for word in ["organic", "chocolate", "peppermint"]:
        print(word, "is in", how_often[word], "recalls, weight", round(weight(word), 1))

    for name in ["peppermint mint", "organic peppermint tea", "PB cookies"]:
        print("\nLooking for:", name)
        for score, recall in find_by_name(name):
            print(f"  {score:.0%}", recall["product_description"][:80])