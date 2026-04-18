import pytest

from ecom_mcp.adapters.flipkart import FlipkartAdapter
from ecom_mcp.errors import BrowserRequiredError


def test_fetch_plan_for_search_has_url_and_js() -> None:
    plan = FlipkartAdapter().fetch_plan_for_search("aqara hub m3")
    assert plan.url == "https://www.flipkart.com/search?q=aqara%20hub%20m3"
    assert "data-id" in plan.extract_js
    assert plan.wait_for == "[data-id]"


def test_fetch_plan_for_details_rejects_pid_only() -> None:
    with pytest.raises(ValueError):
        FlipkartAdapter().fetch_plan_for_details("USGGZ4GDFJTPMUTN")


def test_fetch_plan_for_details_accepts_full_url() -> None:
    url = "https://www.flipkart.com/something/p/itm123?pid=USGGZ4GDFJTPMUTN"
    plan = FlipkartAdapter().fetch_plan_for_details(url)
    assert plan.url == url


async def test_search_raises_browser_required() -> None:
    with pytest.raises(BrowserRequiredError) as exc:
        await FlipkartAdapter().search("aqara")
    assert exc.value.plan.url.endswith("/search?q=aqara")


def test_parse_browser_search_normalizes_live_sample() -> None:
    # Real return value from the live Flipkart page for "aqara hub m3".
    raw = [
        {
            "pid": "USGGZ4GDFJTPMUTN",
            "title": "Bestor USB HUB 4 Port USB Hub for Laptops,Portable",
            "path": "/bestor-usb-hub-4-port-laptops-portable/p/itm177f5c53162e3",
            "image": "https://rukminim2.flixcart.com/image/612/612/xif0q/usb-gadget/x/m/v/a.jpg",
            "price_current": 226,
            "price_original": 999,
            "rating_text": "3.8",
            "reviews_text": "(2,898)",
        },
        {
            "pid": "USGHGH27PXKCPVTS",
            "title": "Bytecore HDMI to VGA Adapter",
            "path": "/bytecore-hdmi/p/itmABC",
            "image": "https://rukminim2.flixcart.com/image/x.jpg",
            "price_current": 500,
            "price_original": 999,
            "rating_text": None,
            "reviews_text": None,
        },
    ]
    hits = FlipkartAdapter().parse_browser_search(raw, "aqara hub m3")
    assert len(hits) == 2

    h0 = hits[0]
    assert h0.site == "flipkart.com"
    assert h0.product_id == "USGGZ4GDFJTPMUTN"
    assert h0.url == (
        "https://www.flipkart.com/bestor-usb-hub-4-port-laptops-portable/"
        "p/itm177f5c53162e3?pid=USGGZ4GDFJTPMUTN"
    )
    assert h0.price is not None
    assert h0.price.amount == 226.0
    assert h0.price.original == 999.0
    assert h0.rating is not None
    assert h0.rating.value == 3.8
    assert h0.rating.count == 2898

    h1 = hits[1]
    assert h1.rating is None  # no rating text
    assert h1.price is not None
    assert h1.price.amount == 500.0


def test_parse_browser_search_skips_cards_without_pid() -> None:
    raw = [{"pid": None, "title": "junk"}, {"pid": "USG123", "title": "ok"}]
    hits = FlipkartAdapter().parse_browser_search(raw, "x")
    assert len(hits) == 1


def test_parse_browser_product() -> None:
    raw = {
        "pid": "USGGZ4GDFJTPMUTN",
        "title": "Bestor USB HUB",
        "price_current": 226,
        "price_original": 999,
        "rating_text": "3.8",
        "reviews_text": "2,898 Ratings",
        "images": ["https://rukminim2.flixcart.com/image/x.jpg"],
        "availability": "in_stock",
        "bullets": ["4 Port USB", "Plug and play"],
    }
    d = FlipkartAdapter().parse_browser_product(
        raw,
        "https://www.flipkart.com/bestor/p/itm123?pid=USGGZ4GDFJTPMUTN",
    )
    assert d.product_id == "USGGZ4GDFJTPMUTN"
    assert d.price is not None
    assert d.price.amount == 226.0
    assert d.rating is not None
    assert d.rating.value == 3.8
    assert d.rating.count == 2898
    assert "Plug and play" in (d.description or "")
    assert d.availability == "in_stock"
