def sanitize_product_urls(urls: list[str], max_urls_without_confirmation: int = 10) -> list[str]:
    return [url for url in urls[:max_urls_without_confirmation] if url.startswith(("http://", "https://"))]
