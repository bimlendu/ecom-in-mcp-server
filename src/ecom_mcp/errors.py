from typing import Literal

AdapterStatus = Literal["blocked", "not_implemented", "error", "not_found"]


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
