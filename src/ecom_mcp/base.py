from abc import ABC, abstractmethod
from typing import Any, ClassVar

from .models import FetchPlan, ProductDetails, SearchHit


class EcomAdapter(ABC):
    name: ClassVar[str]
    base_url: ClassVar[str]
    domain_patterns: ClassVar[list[str]]
    supports_search: ClassVar[bool] = True
    supports_id_lookup: ClassVar[bool] = False

    # Routing metadata — see registry.sites_for_categories()
    categories: ClassVar[list[str]] = []
    description: ClassVar[str] = ""
    is_generalist: ClassVar[bool] = False

    # Browser-fetched adapters set this True and implement the parse_* methods.
    # Their `search` / `get_details` should raise BrowserRequiredError with a
    # FetchPlan so the LLM knows to fetch via claude-in-chrome.
    needs_browser: ClassVar[bool] = False

    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> list[SearchHit]: ...

    @abstractmethod
    async def get_details(self, url_or_id: str) -> ProductDetails: ...

    # Browser-path hooks. Default implementations raise so HTTP adapters
    # don't need to know about them.
    def fetch_plan_for_search(self, query: str, limit: int = 10) -> FetchPlan:
        raise NotImplementedError

    def fetch_plan_for_details(self, url_or_id: str) -> FetchPlan:
        raise NotImplementedError

    def parse_browser_search(self, raw: list[dict[str, Any]], query: str) -> list[SearchHit]:
        """Normalize browser-extracted data (from FetchPlan.extract_js) into SearchHit."""
        raise NotImplementedError

    def parse_browser_product(self, raw: dict[str, Any], url: str) -> ProductDetails:
        """Normalize browser-extracted data (from FetchPlan.extract_js) into ProductDetails."""
        raise NotImplementedError

    async def health_check(self) -> bool:
        return True
