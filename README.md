# eBay E2E Automation

End-to-end test of eBay: search products → filter by price → add items to cart → verify the cart total.
Python 3.12 · Playwright (sync) · pytest · Allure + JUnit XML · Page Object Model · Data-Driven.

> Setup, run commands, assumptions/limitations and the sample report link will be completed during implementation.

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
