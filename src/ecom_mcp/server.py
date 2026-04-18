import asyncio
import logging
from typing import Any

from mcp.server.fastmcp import FastMCP

from .base import EcomAdapter
from .errors import AdapterError
from .registry import (
    all_adapters,
    get_adapter,
    load_plugins,
    resolve_by_url,
    sites_for_categories,
)

logger = logging.getLogger(__name__)

mcp = FastMCP("ecom-in")


async def _run_adapter_search(
    name: str, adapter: EcomAdapter, query: str, limit: int
) -> tuple[str, dict[str, Any]]:
    if not adapter.supports_search:
        return name, {"status": "not_implemented", "message": "search not supported", "results": []}
    try:
        hits = await adapter.search(query, limit)
        return name, {"status": "ok", "results": [h.model_dump() for h in hits]}
    except AdapterError as e:
        return name, {"status": e.status, "message": str(e), "results": []}
    except Exception as e:
        logger.exception("Adapter %s search failed", name)
        return name, {"status": "error", "message": f"{type(e).__name__}: {e}", "results": []}


@mcp.tool()
async def list_supported_sites() -> dict[str, Any]:
    """List every ecommerce adapter loaded by this server and its capabilities.

    Returns a dict keyed by site name with:
      - base_url, supports_search, supports_id_lookup
      - description: free-text of what the site sells
      - categories: list of category tags (e.g., ["furniture", "home_decor"])
      - is_generalist: true for Amazon/Flipkart (they carry everything)

    Use `suggest_sites(categories=[...])` for programmatic routing instead of parsing this.
    """
    return {
        name: {
            "base_url": a.base_url,
            "supports_search": a.supports_search,
            "supports_id_lookup": a.supports_id_lookup,
            "description": a.description,
            "categories": a.categories,
            "is_generalist": a.is_generalist,
        }
        for name, a in all_adapters().items()
    }


@mcp.tool()
async def suggest_sites(categories: list[str]) -> dict[str, Any]:
    """Return which sites likely carry products in the given categories.

    Call this before `search_products` to avoid querying irrelevant sites —
    e.g., don't search Urban Ladder for smart-home hubs, or Modo for dining tables.

    Generalist sites (Amazon, Flipkart) always match.

    Args:
        categories: Product categories, e.g., ["smart_home"] or ["furniture", "home_decor"].
                    Case-insensitive; spaces and dashes are normalized to underscores.
                    Known tags: smart_home, iot, home_automation, furniture, home_decor,
                    kitchen, lighting, storage, mattress, industrial, tools, electrical,
                    safety, mro, hardware, electronics, accessories, gadgets.

    Returns: {matched: [...], skipped: {site: reason}}
    """
    matched = sites_for_categories(categories)
    all_sites = all_adapters()
    skipped = {name: f"does not carry {categories}" for name in all_sites if name not in matched}
    return {"matched": matched, "skipped": skipped}


async def _search_products_impl(
    query: str,
    sites: list[str] | None,
    categories: list[str] | None,
    limit_per_site: int,
) -> dict[str, Any]:
    adapters = all_adapters()
    # Precedence: explicit sites > categories > all adapters.
    if sites:
        adapters = {k: v for k, v in adapters.items() if k in sites}
        if not adapters:
            return {"error": f"No matching adapters. Available: {list(all_adapters().keys())}"}
    elif categories:
        matched = set(sites_for_categories(categories))
        adapters = {k: v for k, v in adapters.items() if k in matched}

    results = await asyncio.gather(
        *(_run_adapter_search(n, a, query, limit_per_site) for n, a in adapters.items())
    )
    return dict(results)


@mcp.tool()
async def search_products(
    query: str,
    categories: list[str] | None = None,
    sites: list[str] | None = None,
    limit_per_site: int = 10,
) -> dict[str, Any]:
    """Search for products by name or free-text query across Indian ecommerce sites.

    Args:
        query: Product name or search string (e.g., "boat airdopes 141").
        categories: Product categories to route to relevant sites only
                    (e.g., ["smart_home"] or ["furniture"]).
                    Generalist sites (Amazon, Flipkart) always match.
                    Call `suggest_sites` first to preview routing.
        sites: Explicit override — restricts to these adapters and ignores `categories`.
               (e.g., ["amazon.in", "flipkart.com"])
        limit_per_site: Max results per site. Defaults to 10.

    Returns a dict keyed by site name. Each value has {status, results|message}.
    `status` is one of: ok, blocked, not_implemented, error.
    """
    return await _search_products_impl(query, sites, categories, limit_per_site)


@mcp.tool()
async def get_product_details(url: str) -> dict[str, Any]:
    """Fetch detailed product data (price, rating, images, delivery) from a product URL.

    Auto-detects which adapter to use based on the URL's domain.
    Works for any site whose adapter is loaded — call `list_supported_sites` to check.
    """
    adapter = resolve_by_url(url)
    if not adapter:
        return {"status": "error", "message": f"No adapter found for URL: {url}"}
    try:
        details = await adapter.get_details(url)
        return {"status": "ok", "data": details.model_dump()}
    except AdapterError as e:
        return {"status": e.status, "message": str(e)}
    except Exception as e:
        logger.exception("get_details failed for %s", url)
        return {"status": "error", "message": f"{type(e).__name__}: {e}"}


@mcp.tool()
async def get_amazon_product(asin: str) -> dict[str, Any]:
    """Fetch an Amazon.in product by ASIN (e.g., 'B0BXXXXXXXX').

    ASINs are Amazon's stable 10-character product identifiers.
    Only works if the amazon.in adapter is loaded and functional.
    """
    adapter = get_adapter("amazon.in")
    if not adapter:
        return {"status": "error", "message": "amazon.in adapter not loaded"}
    try:
        details = await adapter.get_details(asin)
        return {"status": "ok", "data": details.model_dump()}
    except AdapterError as e:
        return {"status": e.status, "message": str(e)}
    except Exception as e:
        logger.exception("Amazon get_details failed for %s", asin)
        return {"status": "error", "message": f"{type(e).__name__}: {e}"}


@mcp.tool()
async def compare_prices(
    query: str,
    categories: list[str] | None = None,
    limit_per_site: int = 3,
) -> dict[str, Any]:
    """Search the same query across relevant sites and return side-by-side results.

    Convenience wrapper over search_products for price-comparison use cases.
    If `categories` is given, only queries sites that carry that category
    (plus generalists like Amazon/Flipkart).
    """
    return await _search_products_impl(
        query, sites=None, categories=categories, limit_per_site=limit_per_site
    )


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    load_plugins()
    logger.info("Loaded adapters: %s", list(all_adapters().keys()))
    mcp.run()


if __name__ == "__main__":
    main()
