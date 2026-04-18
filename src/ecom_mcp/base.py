from abc import ABC, abstractmethod
from typing import ClassVar

from .models import ProductDetails, SearchHit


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

    @abstractmethod
    async def search(self, query: str, limit: int = 10) -> list[SearchHit]: ...

    @abstractmethod
    async def get_details(self, url_or_id: str) -> ProductDetails: ...

    async def health_check(self) -> bool:
        return True
