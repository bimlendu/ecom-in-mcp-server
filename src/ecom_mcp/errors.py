from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from .models import FetchPlan

AdapterStatus = Literal["blocked", "not_implemented", "error", "not_found", "needs_browser"]


class AdapterError(Exception):
    def __init__(self, message: str, status: AdapterStatus = "error") -> None:
        super().__init__(message)
        self.status: AdapterStatus = status


class BlockedError(AdapterError):
    def __init__(
        self,
        message: str = "Request blocked by site (bot detection, CAPTCHA, or rate limit).",
    ) -> None:
        super().__init__(message, status="blocked")


class NotImplementedAdapterError(AdapterError):
    def __init__(self, message: str = "Adapter not yet implemented.") -> None:
        super().__init__(message, status="not_implemented")


class NotFoundError(AdapterError):
    def __init__(self, message: str = "Product not found.") -> None:
        super().__init__(message, status="not_found")


class BrowserRequiredError(AdapterError):
    """Raised by adapters that can't be fetched via HTTP — carries a FetchPlan
    the LLM can use via claude-in-chrome tools.
    """

    def __init__(
        self,
        plan: "FetchPlan",
        message: str = "This site requires a real browser; fetch via claude-in-chrome.",
    ) -> None:
        super().__init__(message, status="needs_browser")
        self.plan = plan
