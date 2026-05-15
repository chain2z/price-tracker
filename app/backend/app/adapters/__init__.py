from app.adapters.mock_bigc import MockBigCAdapter
from app.adapters.mock_lotus import MockLotusAdapter
from app.adapters.mock_watsons import MockWatsonsAdapter


def get_mock_adapters():
    return {
        "lotus": MockLotusAdapter(),
        "watsons": MockWatsonsAdapter(),
        "bigc": MockBigCAdapter(),
    }
