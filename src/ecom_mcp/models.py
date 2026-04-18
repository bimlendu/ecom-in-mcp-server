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
