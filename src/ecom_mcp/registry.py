import logging
from importlib.metadata import entry_points

from .base import EcomAdapter

logger = logging.getLogger(__name__)

_registry: dict[str, type[EcomAdapter]] = {}


def register_adapter(cls: type[EcomAdapter]) -> type[EcomAdapter]:
    if not hasattr(cls, "name") or not cls.name:
        raise ValueError(f"{cls.__name__} must define a `name` class attribute")
    if cls.name in _registry:
        logger.warning("Adapter %s already registered — overwriting", cls.name)
    _registry[cls.name] = cls
    return cls


def get_adapter(name: str) -> EcomAdapter | None:
    cls = _registry.get(name)
    return cls() if cls else None


def all_adapters() -> dict[str, EcomAdapter]:
    return {name: cls() for name, cls in _registry.items()}


def resolve_by_url(url: str) -> EcomAdapter | None:
    for cls in _registry.values():
        for pattern in cls.domain_patterns:
            if pattern in url:
                return cls()
    return None


def _normalize_category(s: str) -> str:
    return s.lower().replace(" ", "_").replace("-", "_").strip()


def sites_for_categories(categories: list[str]) -> list[str]:
    """Return names of adapters likely to carry products in any of `categories`.

    Generalist adapters (is_generalist=True) always match.
    Matching is case-insensitive; spaces and dashes normalize to underscores.
    Empty `categories` returns all adapters (no filtering).
    """
    if not categories:
        return list(_registry.keys())

    wanted = {_normalize_category(c) for c in categories}
    matched: list[str] = []
    for name, cls in _registry.items():
        if cls.is_generalist:
            matched.append(name)
            continue
        declared = {_normalize_category(c) for c in cls.categories}
        if declared & wanted:
            matched.append(name)
    return matched


def load_plugins() -> None:
    # Trigger auto-import of built-in adapters (populates _registry via decorator).
    from . import adapters  # noqa: F401

    # Discover external adapters declared via entry points.
    for ep in entry_points(group="ecom_mcp.adapters"):
        try:
            plugin_cls = ep.load()
            if isinstance(plugin_cls, type) and issubclass(plugin_cls, EcomAdapter):
                register_adapter(plugin_cls)
        except Exception as e:
            logger.warning("Failed to load plugin %s: %s", ep.name, e)


def reset_registry() -> None:
    """For tests only — clear the adapter registry."""
    _registry.clear()
