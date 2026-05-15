from app.utils.price_parser import parse_price


def test_parse_price_formats():
    assert parse_price("฿299") == 299
    assert parse_price("299 บาท") == 299
    assert parse_price("THB 1,299") == 1299
    assert parse_price("1,299.00") == 1299
