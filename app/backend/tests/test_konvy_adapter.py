from app.adapters.konvy import _candidate_from_detail_payload, _product_jsonld_from_scripts


def test_konvy_jsonld_product_maps_to_price_candidate():
    product_url = "https://www.konvy.com/vaseline/vaseline-body-wash-luminous-glow-glutaglow-10x-niacinamide-425ml-93335.html"
    product = {
        "@context": "http://schema.org/",
        "@type": "Product",
        "name": "Vaseline Body Wash Luminous Glow Glutaglow 10X Niacinamide 425ml",
        "image": "https://s3.konvy.com/static/team/2023/1213/17024646202655_280x280.jpg.webp",
        "sku": "93335",
        "description": "Vaseline body wash",
        "brand": {"@type": "Thing", "name": "Vaseline"},
        "offers": {"@type": "Offer", "priceCurrency": "THB", "price": "129"},
    }
    body_text = "\n".join(
        [
            "Vaseline Body Wash Luminous Glow Glutaglow 10X Niacinamide 425ml",
            "\u0e3f129",
            "66 \u0e23\u0e35\u0e27\u0e34\u0e27\u0e08\u0e32\u0e01\u0e25\u0e39\u0e01\u0e04\u0e49\u0e32",
            "\u0e3f159-19%",
            "\u0e04\u0e38\u0e13\u0e2d\u0e32\u0e08\u0e08\u0e30\u0e0a\u0e2d\u0e1a\u0e2a\u0e34\u0e48\u0e07\u0e19\u0e35\u0e49",
            "\u0e3f4,990",
        ]
    )

    row = _candidate_from_detail_payload(product_url, product, body_text)

    assert row is not None
    assert row.title == "Vaseline Body Wash Luminous Glow Glutaglow 10X Niacinamide 425ml"
    assert row.current_price == 129
    assert row.original_price == 159
    assert row.brand == "Vaseline"
    assert row.size_text == "425ml"
    assert row.image_url == "https://s3.konvy.com/static/team/2023/1213/17024646202655_280x280.jpg.webp"
    assert row.raw_payload["source"] == "konvy_product_jsonld"
    assert row.raw_payload["sku"] == "93335"


def test_konvy_jsonld_can_be_found_inside_graph_payload():
    script = """
    {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "BreadcrumbList", "name": "Breadcrumbs"},
            {"@type": "Product", "name": "Konvy Product", "offers": {"price": "88"}}
        ]
    }
    """

    product = _product_jsonld_from_scripts([script])

    assert product == {"@type": "Product", "name": "Konvy Product", "offers": {"price": "88"}}
