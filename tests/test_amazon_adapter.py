from ecom_mcp.adapters.amazon_in import AmazonInAdapter
from ecom_mcp.errors import BrowserRequiredError


def test_amazon_fetch_plan_for_search_has_url_and_js() -> None:
    adapter = AmazonInAdapter()
    plan = adapter.fetch_plan_for_search("aqara hub m3", limit=5)
    assert plan.url == "https://www.amazon.in/s?k=aqara%20hub%20m3"
    assert "s-search-result" in plan.extract_js
    assert plan.wait_for == '[data-component-type="s-search-result"]'


def test_amazon_fetch_plan_for_details_from_asin() -> None:
    plan = AmazonInAdapter().fetch_plan_for_details("B0D3M477QD")
    assert plan.url == "https://www.amazon.in/dp/B0D3M477QD"
    assert "productTitle" in plan.extract_js


async def test_amazon_search_raises_browser_required() -> None:
    import pytest

    with pytest.raises(BrowserRequiredError) as exc:
        await AmazonInAdapter().search("aqara")
    assert exc.value.plan.url.endswith("/s?k=aqara")


def test_amazon_parse_browser_search_normalizes_live_sample() -> None:
    # This sample is the actual return value from the live Amazon page for
    # "aqara hub m3", produced by the adapter's extract_js.
    raw = [
        {
            "asin": "B08Y1PJZZH",
            "title": "Smart Hub M2 (2.4 GHz Wi-Fi Required), Smart Home Bridge",
            "brand": "Aqara",
            "price_whole": "6399",
            "original_price_text": "₹11,000",
            "rating_aria": "4.2 out of 5 stars, rating details",
            "reviews_aria": "3,232 ratings",
            "image": "https://m.media-amazon.com/images/I/61NPoJvjA4L._AC_UL320_.jpg",
        },
        {
            "asin": "B0D3M477QD",
            "title": "Hub M3 | Multi Protocol and Matter hub",
            "brand": "Aqara",
            "price_whole": None,
            "original_price_text": None,
            "rating_aria": "3.7 out of 5 stars, rating details",
            "reviews_aria": None,  # no reviews
            "image": "https://m.media-amazon.com/images/I/61UawOEWLBL._AC_UL320_.jpg",
        },
    ]
    hits = AmazonInAdapter().parse_browser_search(raw, "aqara hub m3")
    assert len(hits) == 2

    h0 = hits[0]
    assert h0.site == "amazon.in"
    assert h0.product_id == "B08Y1PJZZH"
    assert h0.url == "https://www.amazon.in/dp/B08Y1PJZZH"
    assert h0.price is not None
    assert h0.price.amount == 6399.0
    assert h0.price.original == 11000.0
    assert h0.rating is not None
    assert h0.rating.value == 4.2
    assert h0.rating.count == 3232
    assert h0.image is not None

    h1 = hits[1]
    assert h1.product_id == "B0D3M477QD"
    # Missing price → price is None, not error
    assert h1.price is None
    assert h1.rating is not None
    assert h1.rating.value == 3.7
    assert h1.rating.count == 0  # default when review_aria missing


def test_amazon_parse_browser_search_skips_cards_without_asin() -> None:
    raw = [{"asin": None, "title": "junk"}, {"asin": "B0123456AB", "title": "ok"}]
    hits = AmazonInAdapter().parse_browser_search(raw, "x")
    assert len(hits) == 1
    assert hits[0].product_id == "B0123456AB"


def test_amazon_parse_browser_product_normalizes() -> None:
    raw = {
        "asin": "B08Y1PJZZH",
        "title": "Aqara Smart Hub M2",
        "price_text": "₹6,399",
        "original_price_text": "₹11,000",
        "rating_aria": "4.2 out of 5 stars",
        "reviews_text": "3,232 ratings",
        "brand_text": "Visit the Aqara Store",
        "availability": "In stock",
        "images": ["https://m.media-amazon.com/images/I/61NPoJvjA4L.jpg"],
        "bullets": ["Works with HomeKit", "Zigbee 3.0 supported"],
    }
    details = AmazonInAdapter().parse_browser_product(raw, "https://www.amazon.in/dp/B08Y1PJZZH")
    assert details.site == "amazon.in"
    assert details.product_id == "B08Y1PJZZH"
    assert details.price is not None
    assert details.price.amount == 6399.0
    assert details.price.original == 11000.0
    assert details.rating is not None
    assert details.rating.value == 4.2
    assert details.rating.count == 3232
    assert details.availability == "in_stock"
    assert "HomeKit" in (details.description or "")
    assert details.seller == "Visit the Aqara Store"


async def test_search_products_returns_fetch_plan_for_amazon() -> None:
    from ecom_mcp.registry import load_plugins
    from ecom_mcp.server import search_products

    load_plugins()
    res = await search_products("aqara hub", sites=["amazon.in"], limit_per_site=5)
    amazon = res["amazon.in"]
    assert amazon["status"] == "needs_browser"
    assert "fetch_plan" in amazon
    assert amazon["fetch_plan"]["url"].startswith("https://www.amazon.in/s?k=")
    assert amazon["fetch_plan"]["extract_js"]
