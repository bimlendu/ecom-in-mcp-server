from ecom_mcp.registry import load_plugins
from ecom_mcp.server import list_supported_sites, search_products, suggest_sites


async def test_list_supported_sites_includes_all_seven() -> None:
    load_plugins()
    sites = await list_supported_sites()
    assert set(sites.keys()) >= {
        "amazon.in",
        "flipkart.com",
        "moglix.com",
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


async def test_search_products_reports_not_implemented_for_stubs() -> None:
    load_plugins()
    # moglix is still stubbed (requires JS execution — see adapter note)
    result = await search_products("test", sites=["moglix.com"], limit_per_site=3)
    assert result["moglix.com"]["status"] == "not_implemented"
    assert result["moglix.com"]["results"] == []


async def test_search_products_returns_needs_browser_for_amazon() -> None:
    load_plugins()
    result = await search_products("test", sites=["amazon.in"], limit_per_site=3)
    assert result["amazon.in"]["status"] == "needs_browser"
    assert "fetch_plan" in result["amazon.in"]
    assert result["amazon.in"]["fetch_plan"]["extract_js"]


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
    assert "moglix.com" not in matched


async def test_suggest_sites_routes_smart_home() -> None:
    load_plugins()
    r = await suggest_sites(["smart_home"])
    matched = set(r["matched"])
    assert "in.modo.store" in matched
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
    assert set(result.keys()) == {"in.modo.store", "amazon.in", "flipkart.com"}


async def test_search_products_explicit_sites_overrides_categories() -> None:
    load_plugins()
    result = await search_products(
        "test", categories=["smart_home"], sites=["urbanladder.com"], limit_per_site=1
    )
    assert set(result.keys()) == {"urbanladder.com"}
