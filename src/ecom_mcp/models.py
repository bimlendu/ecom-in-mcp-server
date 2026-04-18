from pydantic import BaseModel, ConfigDict


class Price(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: float
    currency: str = "INR"
    original: float | None = None
    discount_pct: int | None = None


class Rating(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float
    count: int


class Delivery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    available: bool
    days_min: int | None = None
    days_max: int | None = None
    fee: float | None = None
    note: str | None = None


class SearchHit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    site: str
    title: str
    url: str
    image: str | None = None
    price: Price | None = None
    rating: Rating | None = None
    product_id: str | None = None


class FetchPlan(BaseModel):
    """Instructions for an LLM to fetch a page via claude-in-chrome.

    The adapter returns one of these when it can't be fetched via HTTP.
    The LLM:
      1. navigates to `url` via mcp__claude-in-chrome__navigate
      2. runs `extract_js` via mcp__claude-in-chrome__javascript_tool to get
         structured data (raw HTML doesn't cross the MCP boundary reliably —
         the tool redacts URL-like strings)
      3. passes the structured result to parse_browser_search /
         parse_browser_product for normalization into our schema
    """

    model_config = ConfigDict(extra="forbid")

    url: str
    extract_js: str  # JS expression whose result is passed to parse_browser_*
    wait_for: str | None = None  # CSS selector to wait for before extracting
    hint: str | None = None  # human-readable guidance for the LLM


class ProductDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    site: str
    title: str
    url: str
    product_id: str | None = None
    description: str | None = None
    images: list[str] = []
    price: Price | None = None
    rating: Rating | None = None
    delivery: Delivery | None = None
    seller: str | None = None
    availability: str | None = None
    specs: dict[str, str] = {}
