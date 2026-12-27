import re

PLAIN = r"(?<!\d)\d{12,14}(?!\d)"
SPACED = r"(?<!\d)\d(?:[ -]?\d){11,13}(?!\d)"


def valid(code):
    code = code.zfill(14)
    if len(code) != 14 or int(code) == 0:
        return False

    total = 0
    for position in range(13):
        digit = int(code[position])
        if position % 2 == 0:
            total += digit * 3
        else:
            total += digit

    check = (10 - total % 10) % 10
    return check == int(code[13])


def find_barcodes(text):
    codes = set()
    for chunk in re.findall(r"\d+(?:[ -]\d+)*", text):
        groups = re.split(r"[ -]", chunk)
        for start in range(len(groups)):
            digits = ""
            for group in groups[start:]:
                digits += group
                if 12 <= len(digits) <= 14 and valid(digits):
                    codes.add(digits.zfill(14))
    return codes


if __name__ == "__main__":
    print(find_barcodes("UPC 8 50008 16079 0 12 oz"))
    