import pytest

from ecom_mcp.adapters.ikea_in import IkeaInAdapter
from ecom_mcp.errors import BrowserRequiredError


def test_fetch_plan_for_search_has_url_and_js() -> None:
    plan = IkeaInAdapter().fetch_plan_for_search("billy bookcase")
    assert plan.url == "https://www.ikea.com/in/en/search/?q=billy%20bookcase"
    assert "plp-fragment-wrapper" in plan.extract_js


async def test_search_raises_browser_required() -> None:
    with pytest.raises(BrowserRequiredError) as exc:
        await IkeaInAdapter().search("billy")
    assert "ikea.com" in exc.value.plan.url


def test_parse_browser_search_normalizes_live_sample() -> None:
    # Real return from the live IKEA search page for "billy bookcase".
    raw = [
        {
            "article_number": "00522047",
            "title": 'BILLY Bookcase, white, 80x28x202 cm (31 1/2x11x79 1/2 ")',
            "path": "/in/en/p/billy-bookcase-white-00522047/",
            "image": (
                "https://www.ikea.com/in/en/images/products/"
                "billy-bookcase-white__0625599_pe692385_s5.jpg?f=xxs"
            ),
            "price_text": "Rs.8,990Rs. 8990",
            "rating_text": "4.6",
            "reviews_text": "2646",
        },
        {
            "article_number": "30522041",
            "title": 'BILLY Bookcase, white, 40x28x202 cm (15 3/4x11x79 1/2 ")',
            "path": "/in/en/p/billy-bookcase-white-30522041/",
            "image": "https://www.ikea.com/in/en/images/products/x.jpg",
            "price_text": "Rs.5,990Rs. 5990",
            "rating_text": "4.7",
            "reviews_text": "1838",
        },
    ]
    hits = IkeaInAdapter().parse_browser_search(raw, "billy bookcase")
    assert len(hits) == 2

    h0 = hits[0]
    assert h0.site == "ikea.com/in"
    assert h0.product_id == "00522047"
    assert h0.url == "https://www.ikea.com/in/en/p/billy-bookcase-white-00522047/"
    assert h0.price is not None
    assert h0.price.amount == 8990.0
    assert h0.rating is not None
    assert h0.rating.value == 4.6
    assert h0.rating.count == 2646
    assert "BILLY" in h0.title

    h1 = hits[1]
    assert h1.price is not None
    assert h1.price.amount == 5990.0


def test_parse_browser_search_skips_items_without_article() -> None:
    raw = [{"article_number": None, "title": "junk"}, {"article_number": "1", "title": "ok"}]
    hits = IkeaInAdapter().parse_browser_search(raw, "x")
    assert len(hits) == 1


def test_parse_browser_product() -> None:
    raw = {
        "article_number": "00522047",
        "title": "BILLY Bookcase, white",
        "price_text": "Rs.8,990",
        "rating_text": "4.6",
        "reviews_text": "2646",
        "images": ["https://www.ikea.com/in/en/images/products/x.jpg"],
        "bullets": ["5 adjustable shelves", "Fiberboard construction"],
    }
    d = IkeaInAdapter().parse_browser_product(
        raw,
        "https://www.ikea.com/in/en/p/billy-bookcase-white-00522047/",
    )
    assert d.product_id == "00522047"
    assert d.price is not None
    assert d.price.amount == 8990.0
    assert d.rating is not None
    assert d.rating.value == 4.6
    assert "adjustable" in (d.description or "")
