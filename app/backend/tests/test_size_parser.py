from app.utils.size_parser import parse_size


def test_parse_size_conversions():
    assert parse_size("2 ลิตร").size_value == 2000
    assert parse_size("2 ลิตร").size_unit == "ml"
    assert parse_size("1.5L").size_value == 1500
    assert parse_size("450 ml").size_value == 450
    assert parse_size("5 kg").size_value == 5000
    assert parse_size("160 กรัม").size_value == 160
