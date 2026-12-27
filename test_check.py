from check import check
from clean import find_barcodes, valid


def test_real_barcode_passes():
    assert valid("850008160790")


def test_typo_fails():
    assert not valid("850008160780")


def test_number_after_barcode_does_not_hide_it():
    assert find_barcodes("UPC 8 50008 16079 0 12 oz") == {"00850008160790"}


def test_empty_boxes_are_not_checked():
    assert check("", "")["result"] == "NOT CHECKED"


def test_bad_barcode_alone_is_not_checked():
    assert check("", "123")["result"] == "NOT CHECKED"