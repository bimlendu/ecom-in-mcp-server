import pytest

from ecom_mcp.adapters.moglix import MoglixAdapter
from ecom_mcp.errors import BrowserRequiredError


def test_fetch_plan_for_search_has_url_and_js() -> None:
    plan = MoglixAdapter().fetch_plan_for_search("drill")
    assert plan.url == "https://www.moglix.com/search?q=drill"
    assert "mp/msn" in plan.extract_js
    assert "unrefined" in (plan.hint or "")  # caveat about query classifier


def test_fetch_plan_for_details_rejects_pid_only() -> None:
    with pytest.raises(ValueError):
        MoglixAdapter().fetch_plan_for_details("msnnkqg73env9x")


async def test_search_raises_browser_required() -> None:
    with pytest.raises(BrowserRequiredError) as exc:
        await MoglixAdapter().search("drill")
    assert exc.value.plan.url.endswith("/search?q=drill")


def test_parse_browser_search_normalizes_live_sample() -> None:
    # Real return from a Moglix CCTV category listing
    raw = [
        {
            "msn": "msnnkqg73env9x",
            "title": "KEI 4+1 Copper RG59 PVC White CCTV Camera Cable",
            "path": "/kei-41-copper-rg59-white-cctv-camera-cable/mp/msnnkqg73env9x",
            "image": "https://cdn.moglix.com/p/lhPteNuc7rfSc-large.jpg",
            "price_current": 2409,
            "price_original": 6075,
            "rating_text": None,
        },
        {
            "msn": "msn4k6zqev73kq",
            "title": "KEI 3+1 Copper RG59 PVC White CCTV Camera Cable",
            "path": "/kei-31-copper-rg59-white-cctv-camera-cable/mp/msn4k6zqev73kq",
            "image": "https://cdn.moglix.com/p/other.jpg",
            "price_current": 1800,
            "price_original": 4500,
            "rating_text": None,
        },
    ]
    hits = MoglixAdapter().parse_browser_search(raw, "cctv cable")
    assert len(hits) == 2

    h0 = hits[0]
    assert h0.site == "moglix.com"
    assert h0.product_id == "msnnkqg73env9x"
    assert h0.url == (
        "https://www.moglix.com/kei-41-copper-rg59-white-cctv-camera-cable/mp/msnnkqg73env9x"
    )
    assert h0.price is not None
    assert h0.price.amount == 2409.0
    assert h0.price.original == 6075.0

    h1 = hits[1]
    assert h1.price is not None
    assert h1.price.amount == 1800.0


def test_parse_browser_search_skips_items_without_msn() -> None:
    raw = [{"msn": None, "title": "junk"}, {"msn": "msnabc", "title": "ok", "path": "/a/mp/msnabc"}]
    hits = MoglixAdapter().parse_browser_search(raw, "x")
    assert len(hits) == 1


def test_parse_browser_product() -> None:
    raw = {
        "msn": "msnnkqg73env9x",
        "title": "KEI CCTV Cable",
        "price_current": 2409,
        "price_original": 6075,
        "rating_text": None,
        "reviews_text": None,
        "images": ["https://cdn.moglix.com/p/x.jpg"],
        "bullets": ["90m length", "Copper core"],
    }
    d = MoglixAdapter().parse_browser_product(
        raw, "https://www.moglix.com/kei-cable/mp/msnnkqg73env9x"
    )
    assert d.product_id == "msnnkqg73env9x"
    assert d.price is not None
    assert d.price.amount == 2409.0
    assert "Copper" in (d.description or "")
