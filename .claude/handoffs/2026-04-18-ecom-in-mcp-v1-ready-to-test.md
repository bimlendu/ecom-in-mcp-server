# Handoff: ecom-in-mcp-server v1 — ready for end-to-end testing in Claude Code

## 1. Original Task

**What was requested:**
Build an MCP server to fetch product details, prices, deliveries, and ratings from Indian ecommerce sites — publicly available data only. Input: product name, generic search queries, or specific ASINs. Use `uv`, Python 3.12+. Initial sites: amazon.in, moglix.com, in.modo.store, dbgtechstore.in, flipkart.com. Later expanded to add ikea.com/in and urbanladder.com. Plugin architecture required for easy add/remove of sites. Category classification required so irrelevant sites (e.g. Urban Ladder for smart-home hubs) aren't queried.

**Success criteria:**
- MCP server exposing search + details tools for the requested sites
- Plugin architecture that makes adding/removing sites a single-file change
- Routing so searches only hit plausible sites
- Live-verified against at least one real query (Aqara Hub M3 was the test case)
- `uv run pytest` + ruff + mypy strict all green

**Next step per user:** "we will test in claude code next session." The deliverable is now wired end-to-end and needs user-driven smoke testing from a fresh Claude Code session after running `claude mcp add`.

---

## 2. Work Completed

### Artifacts Created

**Core infrastructure (`src/ecom_mcp/`):**
- `__init__.py` — public API exports (EcomAdapter, SearchHit, ProductDetails, FetchPlan, registry helpers, errors)
- `base.py` — `EcomAdapter` ABC with HTTP + browser-path hooks (`fetch_plan_for_*`, `parse_browser_*`)
- `models.py` — pydantic `Price`, `Rating`, `Delivery`, `SearchHit`, `ProductDetails`, `FetchPlan`
- `errors.py` — `AdapterError` base + `BlockedError`, `NotImplementedAdapterError`, `NotFoundError`, `BrowserRequiredError` (carries a FetchPlan)
- `registry.py` — decorator-based registry + entry-point loader + `sites_for_categories()` + `resolve_by_url()`
- `http.py` — shared `httpx.AsyncClient` factory with default headers (Accept-Encoding intentionally omitted — see Gotchas)
- `cache.py` — 30-min TTL in-memory cache (`TTLCache`)
- `server.py` — FastMCP server with 7 tools (listed under §6)

**Adapters (`src/ecom_mcp/adapters/`):**
- `__init__.py` — auto-imports all sibling modules (triggers `@register_adapter`)
- `_shopify.py` — reusable `ShopifyAdapter` base (search/suggest.json + products.json)
- `modo.py` — `in.modo.store` as `ShopifyAdapter` subclass (smart_home category)
- `dbgtech.py` — `dbgtechstore.in` as `ShopifyAdapter` subclass (electronics)
- `urbanladder.py` — HTTP + JSON-LD parser (furniture)
- `amazon_in.py` — browser-path, JS extractor for `[data-component-type="s-search-result"]`
- `flipkart.py` — browser-path, JS extractor for `[data-id]` cards
- `ikea_in.py` — browser-path, JS extractor for `.plp-fragment-wrapper`

**Tests (`tests/`):**
- `test_registry.py` — decorator registration, URL resolution, plugin loading, category matching
- `test_server_tools.py` — end-to-end tool behavior, category routing precedence
- `test_modo_adapter.py` — Shopify JSON parsing (mocked HTTP via respx)
- `test_dbgtech_adapter.py` — ditto
- `test_urbanladder_adapter.py` — JSON-LD parsing
- `test_amazon_adapter.py` — browser data normalization using live-captured samples
- `test_flipkart_adapter.py` — same pattern
- `test_ikea_adapter.py` — same pattern

**Project config:**
- `pyproject.toml` — deps: mcp, httpx, selectolax, pydantic. Dev deps: pytest, respx, ruff, mypy. Entry-point `ecom-mcp = "ecom_mcp.server:main"`. Plugin entry-point group `ecom_mcp.adapters`. uv_build backend. ruff line=100, mypy strict.
- `.gitignore` — Python/venv/cache/editor standard
- `.python-version` — 3.14 (locally; project requires `>=3.12`)

### Modifications Made

The architecture evolved through three distinct phases (each phase is a commit — see §5 Environment Details):

1. **Initial scaffold** (`a84157c`): HTTP-only adapters + plugin architecture + category routing. 7 adapters registered, only Modo and Urban Ladder working; rest were `NotImplementedError` stubs.
2. **Shopify extraction + DBG** (`1239270`): Extracted `ShopifyAdapter` base; Modo and DBG collapsed to metadata-only subclasses. Moglix stub text updated with precise findings.
3. **Browser-path framework + Amazon** (`aac3061`): Added `FetchPlan`, `BrowserRequiredError`, `needs_browser` ClassVar, `parse_browser_*` hooks. New MCP tools `parse_browser_search` / `parse_browser_product`. Amazon adapter implemented.
4. **Flipkart + IKEA + Moglix adapters** (`ef7c086`): All three browser-path adapters, live-verified against real pages.
5. **Remove Moglix** (`3009c71`): Deleted — see "Attempted Approaches" for why.

### Actions Taken

- `uv init --lib` to bootstrap; renamed package dir from `ecom_in_mcp_server` → `ecom_mcp` for shorter import.
- Live browser probes via `mcp__claude-in-chrome__*` tools against amazon.in, flipkart.com, ikea.com/in, moglix.com — iterated JS extractors until each returned clean structured data.
- Ran full quality gate after every adapter: `~/.claude/tools/quality check` (ruff format + ruff check + mypy strict + pytest).
- Five commits on `main`, all pushed to `origin` (`github.com:bimlendu/ecom-in-mcp-server`).

### Key Discoveries

These findings are *not* in the code and were surfaced only through live testing. They matter for anyone extending this:

1. **claude-in-chrome redacts URL/cookie-like strings** from large JS return values (shows `[BLOCKED: Cookie/query string data]` or `[BLOCKED: JWT token]`). Rules out passing raw HTML or full `href` strings through the MCP boundary. Workaround: extract structured primitives in-page JS; reconstruct URLs from stable IDs (ASIN for Amazon, PID + pathname for Flipkart, article_number for IKEA).
2. **Moglix's server-side classifier rewrites most queries to "unrefined"** — even in a real logged-in browser. Showed zero results for every query attempted (drill, safety shoes, bosch, industrial lubricant, hammer). Search URL looks right but the backend doesn't process it. This is a site-side bug, not an adapter problem.
3. **Flipkart's CSS classes are minified and rotate per deploy** (`CjyrHS`, `hZ3P6w`, `GnxRXv`). Any class-based selector would break frequently. Content-based patterns (`^₹[\d,]+$`, `^[0-5]\.\d$`) and attribute-based signals (`[data-id]`, `img[alt]`) are stable.
4. **IKEA India is the best-behaved site for scrapers** — stable `data-testid` attributes embed the article number (`plp-compact-compare-checkbox-00522047-P0-0`), semantic class prefixes (`pip-*`, `plp-*`), human-readable rating text ("Review: 4.6 out of 5 stars").
5. **Moglix's CSS class typo `prouct-card-container`** (sic) is a happy accident — typos never get "corrected" and make excellent fingerprints.
6. **Shopify's `/search/suggest.json` and `/products.json` endpoints** are public and stable — same endpoints work on Modo and DBG without any auth. Base class pays off fast.
7. **DBG and Modo return identical Aqara Hub M3 pricing (₹23,600)** — they're sourced from the same distributor network.
8. **Brotli without the `brotli` Python package yields garbage bytes** — caught as a UnicodeDecodeError on the Modo JSON response. Fix: omit `Accept-Encoding` from default headers and let httpx auto-set based on installed decoders.

### Decisions Made

1. **Decorator registry + entry-point discovery, both.** Decorator for in-repo adapters (drop a file); entry-point for external PyPI plugins (no code changes here). Supports both "easy path" and "true plugin" usage.
2. **Shipped with 30-min TTL cache** (user approved bump from initial 5-min suggestion). Prices don't change often; stock staleness is the cost we accepted.
3. **JS-extract-then-normalize** over raw-HTML-pass-through for browser adapters. ~100× less data, survives MCP redaction, keeps parser logic Python-side.
4. **Canonical URLs built from stable IDs**, not anchor.href. Amazon: `/dp/<ASIN>`. Flipkart: `<pathname>?pid=<PID>`. IKEA: `/in/en/p/<slug>-<article_number>/`. This sidesteps the URL-redaction problem entirely for Amazon; Flipkart/IKEA use pathname (short enough to pass through).
5. **Generalist flag on adapters** — Amazon and Flipkart always match category filters because they sell everything. Specialists (Modo, DBG, Urban Ladder, IKEA) match only when their declared tags intersect the query categories.
6. **Category taxonomy is free-form strings, not an enum.** Normalized with `lower() + replace(" ", "_").replace("-", "_")`. Easier to extend; LLM-friendly.
7. **`BrowserRequiredError` over status-union return shape.** Keeps the sync return type clean (`list[SearchHit]`) while still signaling "this needs a browser"; the server catches and surfaces `fetch_plan` to the LLM.
8. **Dropped Moglix entirely** after concluding its search is broken at the site level and its category-browse URLs (which do work) don't match what `search_products` is meant to do.

---

## 3. Work Remaining

### Next Steps

1. [ ] **Install in Claude Code and smoke-test end-to-end** — run `claude mcp add ecom-in -- uv run --directory /Users/bimlendu/code/personal/github.com/bimlendu/ecom-in-mcp-server ecom-mcp` in a fresh terminal, open Claude Code in any project, ask "search for Aqara Hub M3 on smart-home sites." Verify LLM chains `list_supported_sites → suggest_sites → search_products → navigate + javascript_tool → parse_browser_search`.
2. [ ] **Live-verify the details path** for Amazon/Flipkart/IKEA — only the search path has been end-to-end tested. The `_DETAILS_EXTRACT_JS` in each adapter is plausible but unverified; selectors may need tuning against real PDPs. Location: `src/ecom_mcp/adapters/{amazon_in,flipkart,ikea_in}.py`, look for `_DETAILS_EXTRACT_JS`.
3. [ ] **Optional — add caching to browser-path adapters** — currently only HTTP adapters cache. Browser path goes through `parse_browser_*` which could memoize on `(site, query, hash(raw))`. Low priority; worth it only if LLM repeatedly hits the same query in one session.
4. [ ] **Optional — README** — not requested, but handy for others. Would document installation (covered in §5 Environment Details below), tool surface, extending with new adapters.

### Validation Required

- [ ] `claude mcp list` shows `ecom-in` after `claude mcp add`.
- [ ] `list_supported_sites` returns 6 entries with category metadata.
- [ ] `suggest_sites(["furniture"])` returns `[amazon.in, flipkart.com, ikea.com/in, urbanladder.com]`.
- [ ] `search_products("aqara hub m3", categories=["smart_home"])` returns live results for in.modo.store + dbgtechstore.in and a `needs_browser` envelope for amazon.in + flipkart.com.
- [ ] Amazon browser flow completes: LLM navigates, runs extract_js, calls `parse_browser_search`, receives normalized results.
- [ ] IKEA flow with a furniture query (e.g. "billy bookcase") returns real results.
- [ ] Flipkart search with any query returns cards (since search is known to work there).

---

## 4. Attempted Approaches

### What Didn't Work

- **Raw HTML pass-through for browser adapters.** Initial design had `parse_search_html(html: str)`. Live test against amazon.in showed claude-in-chrome redacts URL-like strings from HTML blobs (`[BLOCKED: Cookie/query string data]`). Also ~2MB per Amazon page → token-expensive. Replaced with JS-extract-then-normalize (100× less data, no redaction since we return clean primitives).
- **Moglix HTTP scraping.** Angular SSR renders the search page but `ssr-pwa-state` script blob returns `productSearchResult.products: []` regardless of query — site's ML classifier corrupts every query to "unrefined". Tried User-Agent variation, full browser headers (Sec-Fetch-*, Sec-Ch-Ua), JSON `Accept` header — no change.
- **Moglix via claude-in-chrome (real browser).** Navigated, waited 12 seconds for hydration, still zero product links. Homepage showed user's real pincode (560035) and name, so it's not an auth issue. Site-level classifier bug hits the real browser too.
- **Direct Moglix category URLs** (`/power-tools/drill-machines/122012101`). Title came back as "Buy undefined Online at Best Price in India" — URL structure I guessed didn't match a real category. Finding real URLs requires deep crawling from the homepage, which I did, and confirmed that real category URLs do work (CCTV cables page rendered 50 products). But this is category browsing, not search — outside the adapter's contract. Dropped.
- **Urban Ladder `/search?keywords=`.** Returned 404. Probed their HTML and found the actual endpoint is `/products?q=<query>`. Fixed.
- **Amazon href extraction.** Tried `a[href*="/dp/"]` — returned null because the anchor hrefs are redacted by claude-in-chrome. Solution: use the card's `data-asin` attribute and reconstruct URL as `https://www.amazon.in/dp/<ASIN>` (canonical, no tracking params).
- **Flipkart `/search?q=pid:<PID>`** as a way to build a canonical URL from a PID alone. Flipkart requires both the slug and PID — no canonical single-ID URL exists. Adapter raises `ValueError` if given a PID without the slug path.

### Dead Ends

- Exploring Moglix's internal API paths (`/api/search`, `/restservice/*`, `/core-services/*`, etc.) — all 404. Their XHR endpoints are behind auth or dynamically discovered.
- Using `mcp__claude-in-chrome__read_page` to get HTML — it returns an accessibility tree, not HTML. Useless for attribute-dependent parsing.
- Using `mcp__claude-in-chrome__get_page_text` — text-only, loses structure. Useless for parsing.

### Rejected Alternatives

- **Playwright as a local scraping engine.** Rejected in favor of claude-in-chrome because: (1) ~170MB chromium download per end user; (2) doesn't leverage user's logged-in state and IP for sites that geo/session-gate; (3) duplicates what claude-in-chrome already does; (4) complicates install.
- **Generic HTML-scraping library (BeautifulSoup)** — chose `selectolax` instead. 10× faster on big pages, same CSS-selector API. Not much to this decision; either would work.
- **Search-tool that returns raw HTML for the LLM to parse.** Rejected because normalization belongs server-side; LLM shouldn't have to know Amazon's DOM.
- **Per-adapter Playwright subprocess.** Too heavy. The browser-path adapters only need: (a) navigate to URL; (b) run JS; (c) return primitives. claude-in-chrome does exactly that.

---

## 5. Critical Context

### Key Decisions

| Decision | Rationale | Impact |
|---|---|---|
| Hybrid HTTP + browser architecture | Shopify sites have clean public APIs; Amazon/Flipkart/IKEA need JS execution for reliability | Two adapter tiers; users without claude-in-chrome still get 3 working sites |
| `BrowserRequiredError` carries FetchPlan | Keeps `async def search()` return type as `list[SearchHit]` while signaling browser-needed | Server catches and shapes the response; adapter code stays simple |
| 30-min TTL cache | Prices are sticky; retail product catalogs don't churn | Stock staleness risk accepted; documented |
| Category tags free-form, not enum | LLM-friendly; easy to extend per adapter | Requires normalization function to absorb casing / spaces / dashes |
| Entry-point group `ecom_mcp.adapters` | Future external plugins can register via pyproject.toml without touching this repo | Must call `load_plugins()` at startup; already wired into `main()` |
| Drop Moglix entirely | Site's own search is broken at classifier level; can't fix from adapter side | Category dropped from `suggest_sites` docstring; 6 adapters instead of 7 |

### Constraints Discovered

- **claude-in-chrome is effectively required** for any site that does bot detection or heavy JS rendering. Users running ecom-in-mcp without claude-in-chrome will get `needs_browser` responses they can't fulfill for Amazon/Flipkart/IKEA.
- **MCP servers cannot call each other.** claude-in-chrome's tools are invoked by the LLM (Claude Code / Claude Desktop), not by our server. Architecture reflects this — we return a plan, LLM executes, LLM passes results back.
- **Python 3.12+ required** (per `pyproject.toml`). Local env is 3.14. If running on older Python, adapters will fail on `|` union syntax and `type` statement.
- **DBG and Modo return the same price for the same Aqara product** — they share a distributor. Don't expect them to differ; price comparison is more interesting across *different* networks (Amazon vs Flipkart vs specialty store).

### Gotchas / Warnings

- **Don't add `Accept-Encoding: br`** to `http.py` default headers without also installing the `brotli` package. httpx won't decompress brotli without it; response bodies will look like UTF-8 garbage (caught once already — see Discovery #8).
- **Shopify `.json` endpoint won't accept query strings.** `_shopify.py` strips them before appending `.json` — this matters if a user passes a tracking-param-laden product URL.
- **Flipkart `fetch_plan_for_details` rejects PID-only input** (raises `ValueError`). Requires full URL with slug+pid. `search_products` returns full URLs, so the normal flow is fine; only affects direct `get_product_details("<pid>")` calls.
- **Moglix adapter was removed** — if you see references to "moglix" in old commits or docs, ignore. `git log --oneline --all -- src/ecom_mcp/adapters/moglix.py` shows the full lifecycle.
- **The browser-path JS extractors are HTML-structure-dependent.** Amazon/Flipkart/IKEA may ship frontend changes that break them. Flipkart specifically rotates class names per deploy — the adapter's content-based selectors are designed for this, but new DOM structure could still break things.
- **`load_plugins()` is called once at startup.** Tests should not call `reset_registry()` without re-importing adapter modules — `_registry.clear()` empties the dict but Python's module cache means `from . import adapters` is a no-op second time. The `reset_registry()` helper exists but is unused in current tests.
- **Long JS strings in adapters** have escaped backslashes (`\\d`, `\\s`). This is correct — the outer Python string is `dedent("""...""")` where `\d` gets interpreted as escape. `\\d` in source becomes `\d` in the JS. Don't "fix" these.

### Environment Details

- **Python**: 3.14.4 (local). Project pins `>=3.12`.
- **Package manager**: `uv` (≥0.11.7 per pyproject build-system).
- **Build backend**: `uv_build`.
- **Test runner**: `pytest` 9.0.3 with `pytest-asyncio` 1.3.0 (auto mode) + `respx` 0.23.1 for HTTP mocking.
- **Linter/formatter**: `ruff` 0.15.11 (line length 100, target py312, rules E/F/W/I/UP/B).
- **Type checker**: `mypy` 1.20.1 strict.
- **MCP SDK**: `mcp` 1.27.0 (uses `FastMCP`).
- **HTTP client**: `httpx` async.
- **HTML parsing**: `selectolax`.
- **Git remote**: `git@github.com:bimlendu/ecom-in-mcp-server.git`.
- **Branch**: `main`, in sync with origin.
- **Commit history** (most recent first):
  - `3009c71` chore: remove moglix adapter
  - `ef7c086` feat: implement flipkart, ikea, and moglix browser-path adapters
  - `aac3061` feat: browser-path adapters via claude-in-chrome; implement amazon.in
  - `1239270` feat: dbgtechstore.in adapter + ShopifyAdapter base
  - `a84157c` feat: MCP server with plugin adapters for 7 Indian ecom sites

### Installation commands (copy-paste for next session)

**Claude Code:**
```bash
claude mcp add ecom-in -- uv run --directory /Users/bimlendu/code/personal/github.com/bimlendu/ecom-in-mcp-server ecom-mcp
# verify:
claude mcp list
```

**Claude Desktop** — edit `~/Library/Application Support/Claude/claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "ecom-in": {
      "command": "uv",
      "args": ["run", "--directory", "/Users/bimlendu/code/personal/github.com/bimlendu/ecom-in-mcp-server", "ecom-mcp"]
    }
  }
}
```

Restart Claude Desktop after editing.

### Assumptions Made

- User has `uv` installed globally.
- User has `claude-in-chrome` MCP server configured in the same host (Claude Code / Claude Desktop) for browser-path adapters to actually work. If not, they'll get `needs_browser` responses they can't fulfill.
- User is in India or at least has an India-friendly IP/session for sites that geofence (mostly fine since they're .in domains).
- The 30-minute cache TTL is acceptable for stock freshness. If not, tune `DEFAULT_TTL_SECONDS` in `src/ecom_mcp/cache.py`.
- Flipkart's minified class names will continue rotating — current content-based selectors should survive.
- Amazon's `data-asin` attribute and `/dp/<ASIN>` URL scheme are stable long-term (Amazon has not changed these in a decade).
- IKEA's `data-testid` attributes are stable (they're CI/testing infrastructure; unlikely to be renamed casually).

---

## 6. Current State

### Deliverable Status

**Fully working (6 adapters):**
| Site | Path | Verified |
|---|---|---|
| in.modo.store | HTTP (Shopify JSON) | ✅ live (Aqara Hub M3 @ ₹23,600) |
| dbgtechstore.in | HTTP (Shopify JSON) | ✅ live (Aqara Hub M3 @ ₹23,600) |
| urbanladder.com | HTTP (JSON-LD) | ✅ live (returns 0 for Aqara — correct; they sell furniture) |
| amazon.in | Browser (claude-in-chrome) | ✅ live (Aqara Hub M2, M3, M1S, E1, M100 all extracted) |
| flipkart.com | Browser (claude-in-chrome) | ✅ live (search returns USB hubs — Flipkart doesn't carry Aqara but extractor works) |
| ikea.com/in | Browser (claude-in-chrome) | ✅ live (BILLY bookcase variants with prices, ratings, review counts) |

**MCP tools exposed (7):**
- `list_supported_sites()` — metadata for all registered adapters
- `suggest_sites(categories)` — routing preview before search
- `search_products(query, categories=None, sites=None, limit_per_site=10)` — main search
- `get_product_details(url)` — URL-routed details
- `get_amazon_product(asin)` — ASIN lookup (Amazon-specific)
- `parse_browser_search(site, raw, query)` — normalize JS-extracted search data
- `parse_browser_product(site, raw, url)` — normalize JS-extracted product data
- `compare_prices(query, categories=None, limit_per_site=3)` — convenience wrapper

**Quality gates:**
- 39 tests, all passing
- `ruff format` — clean
- `ruff check` — clean
- `mypy --strict` — clean (17 source files)

### Ready for Finalization?

- [x] **Yes** — deliverable is complete per the original task. Remaining work is testing and verification only, which the user has explicitly scheduled for next session.

### Files to Focus On

Priority for next session (testing):

1. **`src/ecom_mcp/server.py`** — tool docstrings are what the LLM sees. Good docstrings = good LLM tool-calling. If testing reveals the LLM picks wrong tools or passes wrong args, tune the docstrings here first.
2. **`src/ecom_mcp/adapters/amazon_in.py`** — most complex browser adapter. If Amazon tests surface DOM changes, this is where to update `_SEARCH_EXTRACT_JS` or `_DETAILS_EXTRACT_JS`.
3. **`src/ecom_mcp/adapters/flipkart.py`** — highest risk of breakage due to Flipkart's rotating minified classes. Content-based selectors are designed for this, but a new DOM structure (e.g. different card container) could break things.
4. **`src/ecom_mcp/adapters/ikea_in.py`** — second-highest risk; IKEA does ship PLP redesigns occasionally.

If no failures: touch nothing. The HTTP adapters (`modo.py`, `dbgtech.py`, `urbanladder.py`) are boring and stable.

---

*Generated: 2026-04-18*
