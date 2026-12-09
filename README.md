# eBay E2E Automation

End-to-end test of eBay: search products → filter by price → add items to cart → verify the cart total.
Python 3.12 · Playwright (sync) · pytest · Allure + JUnit XML · Page Object Model · Data-Driven.

> Setup, run commands and the sample report link will be completed during implementation.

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

Each test still gets its own fresh browser context inside that Chrome (clean cart). When the run ends,
Playwright disconnects and the Chrome window stays open. To go back to the default launch mode:
`Remove-Item Env:TEST_PROFILE`.

## Assumptions & limitations

- **Bot protection / captcha:** eBay blocks automated browsers from some networks. On the development machine,
  Playwright-launched Chromium and Chrome (headless and headed, fresh or persistent profile) got eBay's 403
  "Error Page" on the search results page, while a normal browser worked. Captchas and bot checks are
  **detected and reported, never solved**. The only workarounds are the documented ones: a bounded wait for eBay's
  self-redirecting interstitial, headed mode, and the `attach` profile above.
- **Guest mode by default:** eBay supports a guest cart. Login mode (`EBAY_AUTH_MODE=login` +
  `EBAY_USERNAME`/`EBAY_PASSWORD` env vars) is a stub. It is expected to hit captcha / 2FA and is skipped when
  credentials are missing.
- **Currency:** `max_price` is compared in the currency eBay displays (USD or ILS depending on location).
  There is no FX conversion. Comparing different currencies raises an error instead of giving a wrong answer.
- **Price ranges** ("$10.00 to $20.00") are judged by their **upper bound**, so any random variant stays within budget.
- **Quantity stays 1.** A random quantity would make `total <= budget x count` meaningless.
- **Cart total:** the check uses the cart's **items subtotal**, the "Items (n)" row of eBay's order summary
  (the sum of item prices) as displayed. eBay's "Subtotal" row adds shipping, which depends on the buyer's location.
  It isn't asserted, but it is logged and attached to the Allure report next to the checked value. Example from a
  real run: Items ILS 14.79 + Shipping ILS 67.94 = Subtotal ILS 82.73.
- **Unavailable items** (ended, out of stock, no "Add to cart", auction-only, rejected variant) are skipped and
  logged with a screenshot. The cart assertion still uses `len(urls)`, as in the assignment.
- **Relevance:** results after eBay's "Results matching fewer words" divider and the "Shop on eBay" placeholder
  card are ignored. eBay hides the "Sponsored" label from automation, so sponsored listings that match the query
  and price are treated as normal results.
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
