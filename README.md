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

Inputs come from [`data/search_scenarios.yaml`](data/search_scenarios.yaml). Each entry becomes one parametrized
test (`id`, `query`, `max_price`, `limit`).

## Prerequisites

| Tool | Version used | Needed for |
|---|---|---|
| Python | 3.12 | everything |
| Google Chrome | any recent | only for the `attach` profile |
| Java (JRE/JDK) | 11+ (Temurin 21 used) | generating the Allure HTML report |
| Allure CLI | 2.x (2.46.2 used) | generating / opening the Allure HTML report |

## Setup (Windows PowerShell)

```powershell
git clone <repo-url> ebay-e2e-automation
cd ebay-e2e-automation
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
Copy-Item .env.example .env        # optional: profile / overrides / credentials (git-ignored)
```

## Running

```powershell
# Fast offline unit tests (price parser, Money)
.venv\Scripts\python.exe -m pytest -m unit

# Full suite with the default profile 'local' (Playwright launches a headed Chromium)
.venv\Scripts\python.exe -m pytest

# Headless (CI-style)
$env:TEST_PROFILE = "ci"; .venv\Scripts\python.exe -m pytest

# One scenario only
.venv\Scripts\python.exe -m pytest -k shoes_under_220

# If eBay's bot protection blocks Playwright's own browser: see "Bot protection & the attach profile" below
$env:TEST_PROFILE = "attach"; .venv\Scripts\python.exe -m pytest
```

Configuration: [`config/config.yaml`](config/config.yaml) holds the defaults and the profiles (`local`, `ci`, `attach`).
These values can be overridden with env vars: `EBAY_BASE_URL`, `EBAY_BROWSER`, `EBAY_HEADLESS`, `EBAY_SLOW_MO_MS`,
`EBAY_CONNECTION`, `EBAY_CDP_URL`, `EBAY_DEFAULT_TIMEOUT_MS`, `EBAY_NAVIGATION_TIMEOUT_MS`, `EBAY_INTERSTITIAL_MS`,
`EBAY_AUTH_MODE`, `EBAY_RANDOM_SEED`, `EBAY_LOCALE`, `EBAY_CURRENCY`. Credentials come only from `EBAY_USERNAME` /
`EBAY_PASSWORD`.

`currency` (default `ILS`) is the currency of the `max_price` values. eBay chooses the displayed currency from your
location. If it shows USD, run with `$env:EBAY_CURRENCY = "USD"` (and budgets that make sense in USD); otherwise the
run stops with `CurrencyMismatchError`.

## Reports

| Output | Location |
|---|---|
| Allure raw results | `allure-results/` (every run) |
| JUnit XML | `reports/junit.xml` (every run) |
| Screenshots (per added / skipped item, cart, block pages) | `reports/screenshots/` |
| Playwright trace on failure (also attached in Allure) | `reports/traces/<test>.zip` → `.venv\Scripts\playwright.exe show-trace <zip>` |
| Log | `logs/run.log` |
| **Sample run report (committed)** | [`reports/sample/index.html`](reports/sample/index.html) (single-file Allure) and [`reports/sample/junit.xml`](reports/sample/junit.xml) |

```powershell
allure serve allure-results                                              # build + open in the browser
allure generate allure-results --clean --single-file -o reports/sample   # single-file HTML report
```

In Allure, every flow method is a step. Each item has its own sub-step with a screenshot. The cart step has a
screenshot plus a `cart_total_check` attachment (checked value, shipping-inclusive subtotal, threshold). Failed
tests also get the Playwright trace, a screenshot and the URL of every tab the test opened.

Privacy: every screenshot (per item, cart, block page, failure) masks eBay's delivery-location elements (the header
"ship to" country + postal code and the item page's "Delivery ... to <postal code>" row) with Playwright's `mask` option.

## Test results (live eBay run, 2026-12-09)

Environment: Windows 11, Python 3.12.10, Playwright 1.65.3, `attach` profile (Chrome 158), guest mode, Israeli IP
(prices shown in ILS).

**Default `launch()` profiles:** blocked by eBay bot protection on this network (403 "Error Page" on the search page,
see "Bot protection" below). The run fails fast with `CaptchaDetectedError`, as designed.

**`attach` profile, full suite (sample report in `reports/sample/`): 25 / 25 passed.**

| Scenario | URLs found | Added to cart | Items subtotal | Threshold | Result |
|---|---|---|---|---|---|
| shoes_under_220 | 5/5 | 5 | ILS 426.27 | 220 x 5 = 1100 | passed |
| usb_cable_under_15 | 3/3 | 2 (1 skipped, see below) | ILS 24.51 | 15 x 3 = 45 | passed |
| tshirt_under_30 | 4/4 | 4 | ILS 90.04 | 30 x 4 = 120 | passed |
| unit tests (price parser, Money) | | | | | 22 passed |

What the live runs uncovered and fixed (see git history):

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

Known remaining point: the "add to cart" fix above was made after the full-suite sample run. In that sample run, one
USB item was reported as skipped although it was actually added (the cart showed 3 items). A follow-up run of
`usb_cable_under_15` with the fix passed with 3/3 items added (items subtotal ILS 30.72 <= 45).

The sample report predates the stricter final check (currency compared as `Money`, threshold based on items actually
added, exact cart line count, failure when nothing was added). After that change:

- Unit tests: 27 passed.
- `usb_cable_under_15` live: passed (3/3 added, 3 lines in the cart, items subtotal ILS 24.23 <= 15 x 3 = 45 ILS).
- Full suite in attach mode (2026-12-09 17:49): **3 failed, 27 passed**. All three E2E failures were eBay's bot
  protection, not the cart check. In `shoes_under_220`, 3 items had been added when the 5th item page returned the 403
  "Error Page"; the next two scenarios got the 403 on their search page. The run stopped with
  `CaptchaDetectedError`, a screenshot and a trace, as designed, and was not retried (live runs are kept light).
  The sample report above is therefore still the pre-change 25/25 run. A full passing run with the current code is
  still to be done, after a pause or with a fresh Chrome test profile.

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

**2. Run the tests with the attach profile** (PowerShell, from the project root):

```powershell
$env:TEST_PROFILE = "attach"
.venv\Scripts\python.exe -m pytest tests/test_ebay_cart.py -v
```

All tests share that Chrome profile's own browser context: a new context would be an empty, incognito-like session
without the profile's cookies, and eBay blocks it. Because the cart belongs to that profile, every test first empties
it (precondition step), and only the tabs a test opened are closed afterwards. Items added by the last test stay in
the cart until the next run. When the run ends, Playwright disconnects and the Chrome window stays open. To go back to the default launch mode:
`Remove-Item Env:TEST_PROFILE`.

## Assumptions & limitations

- **Bot protection / captcha:** eBay blocks automated browsers from some networks. On the development machine,
  Playwright-launched Chromium and Chrome (headless and headed, fresh or persistent profile) got eBay's 403
  "Error Page" on the search results page, while a normal browser worked. Captchas and bot checks are
  **detected and reported, never solved**. The only workarounds are the documented ones: a bounded wait for eBay's
  self-redirecting interstitial, headed mode, and the `attach` profile above. The `attach` profile is not immune
  either: after several live runs on the same day, eBay also blocked the attached session partway through a run.
- **Guest mode by default:** eBay supports a guest cart. Login mode (`EBAY_AUTH_MODE=login` +
  `EBAY_USERNAME`/`EBAY_PASSWORD` env vars) is a stub. It is expected to hit captcha / 2FA and is skipped when
  credentials are missing.
- **Currency:** `max_price` is in the configured `currency` (default ILS, `EBAY_CURRENCY` to change it). There is
  no FX conversion. Result prices and the cart total are compared as `Money`, so a price in another currency raises
  `CurrencyMismatchError` instead of being compared by its bare number.
- **Price ranges** ("$10.00 to $20.00") are judged by their **upper bound**, so any random variant stays within budget.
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

A detailed walkthrough of every file, class and function, plus the execution flow and test evidence, is in
[`TECHNICAL_GUIDE.md`](TECHNICAL_GUIDE.md).

```
ebay-e2e-automation/
├── config/        # HOW tests run: config.yaml (defaults + profiles), settings.py
├── data/          # WHAT tests check: search_scenarios.yaml
├── utils/         # generic helpers: price_parser, logger, screenshot, random_selector, data_loader, models
├── pages/         # Page Objects: base_page, home, login, search_results, product, cart
├── flows/         # business logic: auth_flow, search_flow, cart_flow
├── tests/         # fixtures + scenarios: conftest, test_ebay_cart, test_price_parser
└── reports/       # junit.xml + sample Allure report
```

| Layer | Responsibility | Files | Depends on |
|---|---|---|---|
| config | How the tests run: browser, headless, base URL, timeouts, auth mode, seed; profiles + env overrides | `config.yaml`, `settings.py` | nothing |
| data | What the tests check: query, max price, limit per scenario | `search_scenarios.yaml` | nothing |
| utils | Generic helpers with no eBay knowledge; shared models & exceptions | `price_parser.py`, `logger.py`, `screenshot.py`, `random_selector.py`, `data_loader.py`, `models.py` | nothing (external libs only) |
| pages | One class per eBay page: locators + single actions. No business logic, no asserts | `base_page.py`, `home_page.py`, `login_page.py`, `search_results_page.py`, `product_page.py`, `cart_page.py` | utils, config.Settings |
| flows | The assignment's business functions; decide *what* to do, use pages to do it. No locators | `auth_flow.py`, `search_flow.py`, `cart_flow.py` | pages, utils, config.Settings |
| tests | Fixtures, parametrization, calls to flows. No locators, no logic | `conftest.py`, `test_ebay_cart.py`, `test_price_parser.py` | flows, config, utils.data_loader |

### One-way dependency rule

```
tests ──► flows ──► pages ──► utils
```

A layer may import only from layers to its right (plus `config.Settings`, which is passed in, not looked up).
Pages never import flows, utils never import pages, tests never touch locators.
This keeps each layer replaceable: a locator change touches only `pages/`, a rule change only `flows/`, a new scenario only `data/`.
