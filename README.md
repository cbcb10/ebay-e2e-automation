# eBay E2E Automation

End-to-end test of eBay: search products → filter by price → add items to cart → verify the cart total.
Python 3.12 · Playwright (sync) · pytest · Allure + JUnit XML · Page Object Model · Data-Driven.

## The scenario

```python
auth_flow.login_or_guest()                                          # 1. authentication (guest by default)
urls = search_flow.search_items_by_name_under_price("shoes", 220, 5) # 2. search + price filter + XPath + paging
cart_flow.add_items_to_cart(urls)                                    # 3. new tab per item, random variants, screenshot + log
cart_flow.assert_cart_total_not_exceeds(220, len(cart_flow.added_urls))  # 4. items subtotal <= 220 x items actually added
```

The test fails when the search finds nothing, when no item could be added, when the cart does not hold exactly the
items the test added, or when a price or the cart total is in another currency than the configured one.

**Note on the assignment's example** (`assert_cart_total_not_exceeds(220, len(urls))`): the test passes
`len(cart_flow.added_urls)` instead, because items that were skipped (unavailable, out of stock, …) are not in the cart
and must not raise the threshold. Called with `len(urls)`, the check fails by design whenever an item was skipped: the
cart then holds fewer lines than the count it was given.

Inputs come from [`data/search_scenarios.yaml`](data/search_scenarios.yaml). Each entry becomes one parametrized
test (`id`, `query`, `max_price`, `limit`).

## Prerequisites

| Tool | Version used | Needed for |
|---|---|---|
| Python | 3.12 | everything |
| Google Chrome | any recent | only for the `attach` profile |
| Java (JRE/JDK) | 11+ (Temurin 21 used) | generating the Allure HTML report |
| Allure CLI | 2.x (2.46.2 used) | generating / opening the Allure HTML report |

## Setup

Windows (PowerShell):

```powershell
git clone https://github.com/cbcb10/ebay-e2e-automation ebay-e2e-automation
cd ebay-e2e-automation
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
Copy-Item .env.example .env        # optional: profile / overrides / credentials (git-ignored)
```

Linux / macOS (bash/zsh):

```bash
git clone https://github.com/cbcb10/ebay-e2e-automation ebay-e2e-automation
cd ebay-e2e-automation
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium   # on Linux also: --with-deps
cp .env.example .env               # optional: profile / overrides / credentials (git-ignored)
```

## Running

> **Currency – read this first outside Israel.** The budgets in `data/search_scenarios.yaml` are in ILS, the default
> `currency`. eBay picks the displayed currency from your location, so outside Israel it will usually show **USD**,
> and the run then stops with `CurrencyMismatchError` (by design: prices are never compared across currencies). Set
> `EBAY_CURRENCY=USD` and adjust the `max_price` values in the data file to budgets that make sense in USD.

Windows (PowerShell):

```powershell
# Fast offline unit tests (price parser, Money, settings, search rule, paging, cart check)
.venv\Scripts\python.exe -m pytest -m unit

# Offline component test: ProductPage variant selection in headless Chromium on a local mock page (no network)
.venv\Scripts\python.exe -m pytest -m component

# Full suite with the default profile 'local' (Playwright launches a headed Chromium)
.venv\Scripts\python.exe -m pytest

# Headless (CI-style)
$env:TEST_PROFILE = "ci"; .venv\Scripts\python.exe -m pytest

# One scenario only
.venv\Scripts\python.exe -m pytest -k shoes_under_220

# eBay shows USD (outside Israel)
$env:EBAY_CURRENCY = "USD"; .venv\Scripts\python.exe -m pytest

# If eBay's bot protection blocks Playwright's own browser: see "Bot protection & the attach profile" below
$env:TEST_PROFILE = "attach"; .venv\Scripts\python.exe -m pytest
```

Linux / macOS (bash/zsh):

```bash
.venv/bin/python -m pytest -m unit                      # fast offline unit tests
.venv/bin/python -m pytest -m component                 # offline component test (headless Chromium, local HTML)
.venv/bin/python -m pytest                              # full suite, profile 'local' (headed)
TEST_PROFILE=ci .venv/bin/python -m pytest              # headless (CI-style)
.venv/bin/python -m pytest -k shoes_under_220           # one scenario only
EBAY_CURRENCY=USD .venv/bin/python -m pytest            # eBay shows USD
TEST_PROFILE=attach .venv/bin/python -m pytest          # attach profile (see below)
```

Configuration: [`config/config.yaml`](config/config.yaml) holds the defaults and the profiles (`local`, `ci`, `attach`).
These values can be overridden with env vars: `EBAY_BASE_URL`, `EBAY_BROWSER`, `EBAY_HEADLESS`, `EBAY_SLOW_MO_MS`,
`EBAY_CONNECTION`, `EBAY_CDP_URL`, `EBAY_DEFAULT_TIMEOUT_MS`, `EBAY_NAVIGATION_TIMEOUT_MS`, `EBAY_INTERSTITIAL_MS`,
`EBAY_AUTH_MODE`, `EBAY_RANDOM_SEED`, `EBAY_LOCALE`, `EBAY_CURRENCY`, `EBAY_MAX_SEARCH_PAGES` (empty or `none` =
no cap). Credentials come only from `EBAY_USERNAME` / `EBAY_PASSWORD`.

`currency` (default `ILS`) is the currency of the `max_price` values (see the currency note above).

## Reports

| Output | Location |
|---|---|
| Allure raw results | `allure-results/` (every run) |
| JUnit XML | `reports/junit.xml` (every run) |
| Screenshots (per added / skipped item, cart, block pages) | `reports/screenshots/` |
| Playwright trace on failure (also attached in Allure) | `reports/traces/<test>.zip` → `.venv\Scripts\playwright.exe show-trace <zip>` |
| Log | `logs/run.log` |
| **Sample run report (committed)** | [`reports/sample/index.html`](reports/sample/index.html) (single-file Allure) and [`reports/sample/junit.xml`](reports/sample/junit.xml) |

```bash
allure serve allure-results                                              # build + open in the browser
allure generate allure-results --clean --single-file -o reports/sample   # single-file HTML report
```

(Same commands on Windows, Linux and macOS; the Allure CLI needs `JAVA_HOME` set.)

In Allure, every flow method is a step. Each item has its own sub-step with a screenshot. The cart step has a
screenshot plus a `cart_total_check` attachment (checked value, shipping-inclusive subtotal, threshold). Failed
tests also get the Playwright trace, a screenshot and the URL of every tab the test opened.

Privacy: every screenshot (per item, cart, block page, failure) masks eBay's delivery-location elements (the header
"ship to" country + postal code and the item page's "Delivery ... to <postal code>" row) with Playwright's `mask` option.
Allure's "host" label and the JUnit `hostname` attribute contain the machine name; it was removed from the published
sample only (the test code does not change it). Playwright traces (failed tests only) are **not** masked: they store page
snapshots, including the delivery postal code, so don't publish a report of a failed run without removing them.

## Test results (live eBay, separate runs on 2026-12-13)

Environment: Windows 11, Python 3.12.10, Playwright 1.65.3, `attach` profile (Chrome 158), guest mode, Israeli IP
(prices shown in ILS).

**Default `launch()` profiles:** blocked by eBay bot protection on this network (403 "Error Page" on the search page,
see "Bot protection" below). The run fails fast with `CaptchaDetectedError`, as designed.

**`attach` profile, sample report in `reports/sample/`: 58 / 58 passed** (current code, including the strict cart
check, the currency check, the visible-option variant choice, the screenshot masking and the paging loop guard /
optional page cap).

**The runs were made separately, then combined into one report.** eBay's bot protection is rate-based. A full suite
run (3 searches and about 12 item pages within a few minutes) got the attached session blocked with the 403 "Error
Page" partway through, every time it was tried on 2026-12-09, even with a fresh Chrome profile. So the suite was run in
four pytest invocations into one shared Allure results folder, with pauses between the live scenarios:

| Run | Tests | Added to cart / cart lines | Items subtotal | Threshold | Result |
|---|---|---|---|---|---|
| 02:12, offline tests (`-m "unit or component"`) | 55 (54 unit + 1 component) | | | | 55 passed |
| 02:12, `usb_cable_under_15` | 1 | 3 of 3 / 3 (one with a random variant) | ILS 23.39 | 15 x 3 = 45 ILS | passed (137 s) |
| 02:37, `tshirt_under_30` | 1 | 3 of 4 / 3 (item 2 skipped: listing ended / no "Add to cart") | ILS 51.18 | 30 x 3 = 90 ILS | passed (185 s) |
| 04:02, `shoes_under_220` | 1 | 4 of 5 / 4 (two with random variants; item 4 skipped: add to cart timed out) | ILS 424.33 | 220 x 4 = 880 ILS | passed (344 s) |

**Paging was not exercised live.** In all three scenarios the first results page (60 cards) already held `limit`
items within budget, so each search stopped on page 1 with "limit reached" and logged no paging warnings. The paging
rules (moving to the next page, going through every page until "Next" ends, the repeated-page and repeated-items loop
guard, `max_search_pages`) are covered by the offline unit tests in `tests/test_search_paging.py`.

- `reports/sample/index.html`: single-file Allure report generated from the combined results. Its total duration
  (about 2 hours) is the wall-clock span from the first to the last run, pauses included.
- `reports/sample/junit.xml`: the four JUnit files merged, one `<testsuite>` per run with its own timestamp.
- `reports/sample/run.log`: the log lines of the three live runs. Each run logs its variant seed, so its variant
  choices can be replayed with `EBAY_RANDOM_SEED`.
- **Attempts that were blocked are not in the report.** A `shoes_under_220` attempt at 02:54 (about 15 minutes after
  the t-shirt run) was stopped by the 403 page on the fourth item page and not retried right away. Its results,
  JUnit file and trace were removed from the shared folder; the passing run came about an hour later.

This report replaced an earlier sample (42/42, separate runs on 2026-12-09/10, before the paging loop guard and the
configurable page cap). Before that: a 30/30 sample (before the paging, duplicate-URL and visible-option fixes) and a
25/25 single full run made before the strict cart check was added.

What the live runs uncovered and fixed during development:

- **Cart total included shipping.** eBay's "Subtotal" row is items + shipping (+ discounts). The assertion now uses the
  "Items (n)" row, as documented. The order subtotal is still logged and attached. Example: Items ILS 14.79 + Shipping
  ILS 67.94 = Subtotal ILS 82.73.
- **Text XPaths matched `<script>` JSON** ("Out of stock", "no items in your cart"), which marked available items as
  unavailable. Text XPaths now skip `<script>`/`<style>`.
- **Price ranges are split** across several elements ("ILS 10", "to", "ILS 20"). All parts are read, and the upper
  bound is used.
- **Clicks hung on eBay's background navigations** (Playwright: "waiting for scheduled navigations to finish").
  In-page dropdown clicks and the "Add to cart" click use `no_wait_after`, followed by an explicit wait for the real
  result.
- **Variant dropdowns:** a dropdown stays open when the already-selected value is chosen (it is closed explicitly),
  and long lists hide the placeholder (the code waits for any visible option).
- **An item was logged as skipped although it was in the cart** (the "Add to cart" click timed out on background
  navigations). Fixed with `no_wait_after` on that click; the strict check (cart lines == items added) now catches
  such a mismatch.

## Bot protection & the `attach` profile

**Default:** the tests start the browser with a standard Playwright `launch()` (profiles `local` = headed, `ci` = headless).

**If eBay's bot protection blocks it** (eBay's "Something went wrong on our end" 403 page, or a
"Checking your browser" / "Pardon Our Interruption" page that never finishes), the run fails fast with a
`CaptchaDetectedError` and a screenshot, not a timeout. In that case use the **`attach` profile**:
Playwright connects to a Chrome window you started yourself, using Playwright's own
`chromium.connect_over_cdp("http://localhost:9222")`. From that point on everything is regular Playwright code
(navigation, clicks, XPath, screenshots, tracing). Only the browser factory in `tests/conftest.py` knows the
difference; pages and flows are unchanged.

Chrome uses a **dedicated test profile folder** (`%LOCALAPPDATA%\ebay-e2e-chrome-profile`), never your personal profile.

**1. Start Chrome with the debugging port** (PowerShell, separate window, leave it open):

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:LOCALAPPDATA\ebay-e2e-chrome-profile" https://www.ebay.com
```

Linux / macOS equivalents (any dedicated folder works as the profile):

```bash
google-chrome --remote-debugging-port=9222 --user-data-dir="$HOME/.ebay-e2e-chrome-profile" https://www.ebay.com   # Linux
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.ebay-e2e-chrome-profile" https://www.ebay.com                                          # macOS
```

**2. Run the tests with the attach profile** (from the project root):

```powershell
$env:TEST_PROFILE = "attach"
.venv\Scripts\python.exe -m pytest tests/test_ebay_cart.py -v
```

```bash
TEST_PROFILE=attach .venv/bin/python -m pytest tests/test_ebay_cart.py -v
```

All tests share that Chrome profile's own browser context: a new context would be an empty, incognito-like session
without the profile's cookies, and eBay blocks it. Because the cart belongs to that profile, every test first empties
it (precondition step), and only the tabs a test opened are closed afterwards. Items added by the last test stay in
the cart until the next run. When the run ends, Playwright disconnects and the Chrome window stays open. To go back to
the default launch mode: `Remove-Item Env:TEST_PROFILE` (PowerShell) or `unset TEST_PROFILE` (bash/zsh).

## Assumptions & limitations

- **Bot protection / captcha:** eBay blocks automated browsers from some networks. On the development machine,
  Playwright-launched Chromium and Chrome (headless and headed, fresh or persistent profile) got eBay's 403
  "Error Page" on the search results page, while a normal browser worked. Captchas and bot checks are
  **detected and reported, never solved**. The only workarounds are the documented ones: a bounded wait for eBay's
  self-redirecting interstitial, headed mode, and the `attach` profile above. The `attach` profile is not immune
  either: eBay's protection is rate-based, and a full suite in one go (3 searches, about 12 item pages in a few
  minutes) got the attached session blocked every time it was tried. Running the scenarios separately with pauses
  worked (see "Test results"). To build one report from separate runs, pass the same `--alluredir` to each run, then
  `allure generate <dir> --clean --single-file -o reports/sample`.
- **Why no automatic retries:** retrying against eBay makes things worse, not better. The bot protection is
  rate-based, so every retry adds traffic and makes a block more likely, and a retry that happens to pass can hide a
  real failure (a wrong price, a missing item). There is no rerun plugin and no retry loop. A blocked run fails fast
  with `CaptchaDetectedError`, a screenshot of the block page and a clear message; a genuinely flaky single
  interaction is handled by explicit waits for the expected state, not by repeating the step.
- **Guest mode by default:** eBay supports a guest cart. Login mode (`EBAY_AUTH_MODE=login` +
  `EBAY_USERNAME`/`EBAY_PASSWORD` env vars) is a stub. It is expected to hit captcha / 2FA, and it fails fast with
  `AuthError` when the credentials are missing.
- **Currency:** `max_price` is in the configured `currency` (default ILS, `EBAY_CURRENCY` to change it). There is
  no FX conversion. Result prices and the cart total are compared as `Money`, so a price in another currency raises
  `CurrencyMismatchError` instead of being compared by its bare number.
- **Paging:** when a results page has fewer than `limit` items within budget and there is an enabled "Next" link,
  the search moves to the next page. It stops when `limit` items are collected or there is no "Next" page; by
  default there is **no page cap**. Two loop guards stop earlier, with a warning that the result may be partial: the
  next (or newly opened) page URL was already visited (tracking params such as `_trksid`, `_from`, `rt` are ignored
  when comparing), or a page shows no item URL that was not already seen on an earlier page (repeated or empty
  results). A page whose items are all new but over budget is normal and does not stop paging. To bound live runs
  (time, bot protection), set `max_search_pages` in `config.yaml` or `EBAY_MAX_SEARCH_PAGES=<n>`; a capped search
  also logs a "may be partial" warning.
- **Price ranges** ("$10.00 to $20.00") are judged by their **upper bound**, so any random variant stays within budget.
- **Random variants:** for every variant picker (size, color, …) the flow picks a random value among the available
  ones (disabled, out-of-stock and placeholder options are excluded). Each test uses a new random seed, logged and
  attached to Allure as `variant_seed`; `EBAY_RANDOM_SEED=<seed>` replays the same choices.
- **Quantity stays 1.** A random quantity would make `total <= budget x count` meaningless.
- **Cart total:** the check uses the cart's **items subtotal**, the "Items (n)" row of eBay's order summary
  (the sum of item prices) as displayed. eBay's "Subtotal" row adds shipping, which depends on the buyer's location.
  It isn't asserted, but it is logged and attached to the Allure report next to the checked value. Example from a
  real run: Items ILS 14.79 + Shipping ILS 67.94 = Subtotal ILS 82.73.
- **Unavailable items** (ended, out of stock, no "Add to cart", auction-only, rejected variant) are skipped and
  logged with a screenshot. They are not counted: the threshold is `max_price x items actually added`, the cart must
  hold exactly those items, and the test fails if no item could be added.
- **Relevance:** results after eBay's "Results matching fewer words" divider and the "Shop on eBay" placeholder
  card are ignored. eBay deliberately obfuscates the "Sponsored" label: every card has the same hidden reversed text,
  and the visible label is drawn from an obfuscated SVG. This is not decoded, so sponsored listings that match the
  query and price are treated as normal results.
- **Shared cart in `attach` mode:** the cart belongs to the attached Chrome profile, so the cart fixture empties it
  before each test (items from the last test stay until the next run). Don't use that test profile for anything else.
- **Speed:** eBay item pages are heavy. A 5-item scenario takes about 3–5 minutes in attach mode.
- **Live site:** results change all the time, so the E2E test checks invariants (count <= limit, prices <= max,
  total <= threshold), not exact items.

## Architecture

```
ebay-e2e-automation/
├── config/        # HOW tests run: config.yaml (defaults + profiles), settings.py
├── data/          # WHAT tests check: search_scenarios.yaml
├── utils/         # generic helpers: price_parser, logger, screenshot, random_selector, data_loader, models
├── pages/         # Page Objects: base_page, home, login, search_results, product, cart
├── flows/         # business logic: auth_flow, search_flow, cart_flow
├── tests/         # conftest, test_ebay_cart (e2e); unit: test_price_parser, test_settings, test_search_rules,
│                  #   test_search_paging, test_cart_check; component: test_product_variants
└── reports/       # junit.xml + sample Allure report
```

| Layer | Responsibility | Files | Depends on |
|---|---|---|---|
| config | How the tests run: browser, headless, base URL, timeouts, auth mode, seed; profiles + env overrides | `config.yaml`, `settings.py` | nothing |
| data | What the tests check: query, max price, limit per scenario | `search_scenarios.yaml` | nothing |
| utils | Generic helpers with no eBay knowledge; shared models & exceptions | `price_parser.py`, `logger.py`, `screenshot.py`, `random_selector.py`, `data_loader.py`, `models.py` | nothing (external libs only) |
| pages | One class per eBay page: locators + single actions. No business logic, no asserts | `base_page.py`, `home_page.py`, `login_page.py`, `search_results_page.py`, `product_page.py`, `cart_page.py` | utils, config.Settings |
| flows | The assignment's business functions; decide *what* to do, use pages to do it. No locators | `auth_flow.py`, `search_flow.py`, `cart_flow.py` | pages, utils, config.Settings |
| tests | Fixtures, parametrization, calls to flows. No locators, no logic | `conftest.py`, `test_ebay_cart.py`, unit tests (`test_price_parser.py`, `test_settings.py`, `test_search_rules.py`, `test_search_paging.py`, `test_cart_check.py`), component test `test_product_variants.py` | flows, config, utils; pages only in conftest (failure screenshots), the component test and `test_search_paging` (the pure `normalize_page_url`) |

### One-way dependency rule

```
tests ──► flows ──► pages ──► utils
```

A layer may import only from layers to its right (plus `config.Settings`, which is passed in, not looked up).
Pages never import flows, utils never import pages, tests never touch locators.
This keeps each layer replaceable: a locator change touches only `pages/`, a rule change only `flows/`, a new scenario only `data/`.
