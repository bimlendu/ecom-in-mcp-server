from ecom_mcp.registry import load_plugins
from ecom_mcp.server import (
    list_supported_sites,
    parse_browser_product,
    parse_browser_search,
    search_products,
    suggest_sites,
)


async def test_list_supported_sites_includes_all_six() -> None:
    load_plugins()
    sites = await list_supported_sites()
    assert set(sites.keys()) >= {
        "amazon.in",
        "flipkart.com",
        "in.modo.store",
        "dbgtechstore.in",
        "ikea.com/in",
        "urbanladder.com",
    }
    assert sites["amazon.in"]["supports_id_lookup"] is True
    assert sites["urbanladder.com"]["supports_id_lookup"] is False


async def test_list_supported_sites_includes_routing_metadata() -> None:
    load_plugins()
    sites = await list_supported_sites()
    assert sites["amazon.in"]["is_generalist"] is True
    assert sites["in.modo.store"]["is_generalist"] is False
    assert "smart_home" in sites["in.modo.store"]["categories"]
    assert "furniture" in sites["urbanladder.com"]["categories"]
    assert sites["urbanladder.com"]["description"]


async def test_search_products_returns_needs_browser_for_browser_adapters() -> None:
    load_plugins()
    # Browser-path adapters surface a FetchPlan instead of running inline.
    for site in ("amazon.in", "flipkart.com", "ikea.com/in"):
        result = await search_products("test", sites=[site], limit_per_site=3)
        assert result[site]["status"] == "needs_browser", site
        assert result[site]["fetch_plan"]["extract_js"], site


async def test_search_products_invalid_sites_returns_error() -> None:
    load_plugins()
    result = await search_products("test", sites=["nosuch.example.invalid"])
    assert "error" in result


async def test_suggest_sites_routes_furniture_to_furniture_stores() -> None:
    load_plugins()
    r = await suggest_sites(["furniture"])
    matched = set(r["matched"])
    assert "urbanladder.com" in matched
    assert "ikea.com/in" in matched
    assert "amazon.in" in matched  # generalist
    assert "flipkart.com" in matched  # generalist
    assert "in.modo.store" not in matched


async def test_suggest_sites_routes_smart_home() -> None:
    load_plugins()
    r = await suggest_sites(["smart_home"])
    matched = set(r["matched"])
    assert "in.modo.store" in matched
    assert "dbgtechstore.in" in matched
    assert "amazon.in" in matched
    assert "urbanladder.com" not in matched
    assert "ikea.com/in" not in matched


async def test_suggest_sites_is_case_insensitive_and_normalizes() -> None:
    load_plugins()
    r = await suggest_sites(["Smart Home"])  # space, title case
    assert "in.modo.store" in r["matched"]
    r2 = await suggest_sites(["home-decor"])  # dash
    assert "urbanladder.com" in r2["matched"]


async def test_search_products_filters_by_categories() -> None:
    load_plugins()
    result = await search_products("aqara hub", categories=["smart_home"], limit_per_site=3)
    # Only smart_home sites plus generalists are queried.
    assert set(result.keys()) == {"in.modo.store", "dbgtechstore.in", "amazon.in", "flipkart.com"}


async def test_search_products_explicit_sites_overrides_categories() -> None:
    load_plugins()
    result = await search_products(
        "test", categories=["smart_home"], sites=["urbanladder.com"], limit_per_site=1
    )
    assert set(result.keys()) == {"urbanladder.com"}


async def test_parse_browser_search_emits_cleanup_hint() -> None:
    load_plugins()
    raw = [
        {
            "asin": "B08Y1PJZZH",
            "title": "Aqara Smart Hub M2",
            "brand": "Aqara",
            "price_whole": "6399",
            "original_price_text": None,
            "rating_aria": "4.2 out of 5 stars, rating details",
            "reviews_aria": "3,232 ratings",
            "image": "https://example.invalid/img.jpg",
        }
    ]
    result = await parse_browser_search("amazon.in", raw, "aqara")
    assert result["status"] == "ok"
    assert "about:blank" in result["cleanup_hint"]


async def test_parse_browser_product_emits_cleanup_hint() -> None:
    load_plugins()
    raw = {
        "asin": "B08Y1PJZZH",
        "title": "Aqara Smart Hub M2",
        "price_text": "₹6,399",
        "original_price_text": "₹11,000",
        "rating_aria": "4.2 out of 5 stars",
        "reviews_text": "3,232 ratings",
        "availability": "In stock",
        "bullets": [],
    }
    result = await parse_browser_product("amazon.in", raw, "https://www.amazon.in/dp/B08Y1PJZZH")
    assert result["status"] == "ok"
    assert "about:blank" in result["cleanup_hint"]
