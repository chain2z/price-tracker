from app.adapters.mock_data import make_mock_products
from app.adapters.mock_lotus import MockLotusAdapter


class MockTopsAdapter(MockLotusAdapter):
    slug = "tops"
    name = "Tops Thailand"

    def __init__(self) -> None:
        self.products = make_mock_products(self.slug, self.name, "https://www.tops.co.th/th/mock", 1)
