import pytest

from ecom_mcp.base import EcomAdapter
from ecom_mcp.models import ProductDetails, SearchHit
from ecom_mcp.registry import (
    all_adapters,
    get_adapter,
    load_plugins,
    register_adapter,
    resolve_by_url,
    sites_for_categories,
)


class _FakeAdapter(EcomAdapter):
    name = "fake.test"
    base_url = "https://fake.test"
    domain_patterns = ["fake.test"]
    supports_search = True
    supports_id_lookup = False

    async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        return []

    async def get_details(self, url_or_id: str) -> ProductDetails:
        return ProductDetails(site=self.name, title="x", url="https://fake.test/x")


def test_decorator_registers_adapter() -> None:
    register_adapter(_FakeAdapter)
    assert "fake.test" in all_adapters()
    a = get_adapter("fake.test")
    assert a is not None
    assert a.base_url == "https://fake.test"


def test_resolve_by_url() -> None:
    register_adapter(_FakeAdapter)
    resolved = resolve_by_url("https://fake.test/products/abc")
    assert resolved is not None
    assert resolved.name == "fake.test"
    assert resolve_by_url("https://does-not-exist.example/x") is None


def test_load_plugins_registers_built_in_adapters() -> None:
    load_plugins()
    loaded = all_adapters()
    for expected in (
        "amazon.in",
        "flipkart.com",
        "moglix.com",
        "in.modo.store",
        "dbgtechstore.in",
        "ikea.com/in",
        "urbanladder.com",
    ):
        assert expected in loaded, f"{expected} not registered"


def test_sites_for_categories_matches_specialists_and_generalists() -> None:
    load_plugins()
    matched = sites_for_categories(["smart_home"])
    assert "in.modo.store" in matched
    assert "amazon.in" in matched
    assert "urbanladder.com" not in matched


def test_sites_for_categories_empty_returns_all() -> None:
    load_plugins()
    assert set(sites_for_categories([])) == set(all_adapters().keys())


def test_register_adapter_rejects_missing_name() -> None:
    class _Bad(EcomAdapter):
        name = ""
        base_url = "https://x"
        domain_patterns = ["x"]

        async def search(self, query: str, limit: int = 10) -> list[SearchHit]:
            return []

        async def get_details(self, url_or_id: str) -> ProductDetails:
            return ProductDetails(site="x", title="x", url="x")

    with pytest.raises(ValueError):
        register_adapter(_Bad)
