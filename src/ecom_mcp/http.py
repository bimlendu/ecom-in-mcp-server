import httpx

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)

# Accept-Encoding is intentionally omitted — httpx auto-sets it based on
# installed decoders (gzip/deflate always; brotli/zstd only if those packages
# are present). Advertising `br` without the decoder yields garbage bytes.
DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def make_client(
    timeout: float = 15.0,
    extra_headers: dict[str, str] | None = None,
) -> httpx.AsyncClient:
    headers = {**DEFAULT_HEADERS, **(extra_headers or {})}
    return httpx.AsyncClient(
        headers=headers,
        timeout=timeout,
        follow_redirects=True,
        http2=False,
    )
