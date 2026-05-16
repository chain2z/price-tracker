from app.adapters.mock_data import make_mock_products
from app.adapters.mock_lotus import MockLotusAdapter


class MockKonvyAdapter(MockLotusAdapter):
    slug = "konvy"
    name = "Konvy"

    def __init__(self) -> None:
        self.products = make_mock_products(self.slug, self.name, "https://www.konvy.com/mock", 5)
