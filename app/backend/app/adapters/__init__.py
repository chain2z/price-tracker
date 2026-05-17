from app.adapters.bigc import BigCAdapter
from app.adapters.konvy import KonvyAdapter
from app.adapters.lotus import LotusAdapter
from app.adapters.mock_bigc import MockBigCAdapter
from app.adapters.mock_konvy import MockKonvyAdapter
from app.adapters.mock_lotus import MockLotusAdapter
from app.adapters.mock_tops import MockTopsAdapter
from app.adapters.mock_watsons import MockWatsonsAdapter
from app.adapters.tops import TopsAdapter
from app.adapters.watsons import WatsonsAdapter
from app.config import get_settings


def get_mock_adapters():
    return {
        "lotus": MockLotusAdapter(),
        "watsons": MockWatsonsAdapter(),
        "bigc": MockBigCAdapter(),
        "tops": MockTopsAdapter(),
        "konvy": MockKonvyAdapter(),
    }


def get_adapters():
    if get_settings().use_mock_adapters:
        return get_mock_adapters()

    return {
        "lotus": LotusAdapter(),
        "watsons": WatsonsAdapter(),
        "bigc": BigCAdapter(),
        "tops": TopsAdapter(),
        "konvy": KonvyAdapter(),
    }
