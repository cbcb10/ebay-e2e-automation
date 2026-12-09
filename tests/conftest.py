"""Pytest fixtures, browser factory and reporting hooks.

Responsible for:
    Test setup/teardown only: loading Settings, starting the browser (the
    ONLY place that knows about ``launch()`` vs. ``connect_over_cdp()``),
    giving each test its browser context (launch: a fresh context, so a
    clean cart; cdp: the attached Chrome's own profile context, shared by
    all tests, with the cart emptied before each test), Playwright tracing,
    building the flow objects, and on failure attaching the trace, a
    screenshot and the current URL to Allure. Keeps the machine name out of
    the reports (Allure "host" label, JUnit ``hostname``).

Must NOT:
    Contain locators, business logic, or test assertions.

Uses layers:
    config (load_settings); flows (AuthFlow, SearchFlow, CartFlow); utils (logger, screenshot masks);
    pages.base_page (PRIVATE_INFO_SELECTORS, the elements masked in failure screenshots).
"""
from __future__ import annotations

import re
from collections.abc import Generator
from pathlib import Path

import allure
import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from config.settings import Settings, load_settings
from flows.auth_flow import AuthFlow
from flows.cart_flow import CartFlow
from flows.search_flow import SearchFlow
from pages.base_page import PRIVATE_INFO_SELECTORS
from utils.logger import configure_logging, get_logger
from utils.screenshot import mask_locators

PHASE_REPORTS_KEY: pytest.StashKey[dict[str, pytest.TestReport]] = pytest.StashKey()
UNSAFE_CHARS_PATTERN: re.Pattern[str] = re.compile(r"[^A-Za-z0-9_-]+")
JUNIT_HOSTNAME_PATTERN: re.Pattern[str] = re.compile(r'\s+hostname="[^"]*"')
REPORT_HOST_LABEL = "test-runner"
log = get_logger("conftest")


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    """Replace the machine name in Allure's "host" label with a neutral value (reports may be published)."""
    allure_listener = config.pluginmanager.get_plugin("allure_listener")
    if allure_listener is not None and hasattr(allure_listener, "_host"):
        allure_listener._host = REPORT_HOST_LABEL


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session) -> None:
    """Remove the machine name (``hostname`` attribute) from the JUnit XML written by pytest's junitxml plugin."""
    xml_path = getattr(session.config.option, "xmlpath", None)
    if not xml_path:
        return
    junit_file = Path(xml_path)
    if junit_file.is_file():
        content = junit_file.read_text(encoding="utf-8")
        junit_file.write_text(JUNIT_HOSTNAME_PATTERN.sub("", content), encoding="utf-8")


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Load runtime settings once per session and configure logging."""
    loaded = load_settings()
    configure_logging(loaded.logs_dir)
    log.info("Loaded %r", loaded)
    return loaded


@pytest.fixture(scope="session")
def playwright_instance() -> Generator[Playwright, None, None]:
    """Start and stop the Playwright driver."""
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="session")
def browser(playwright_instance: Playwright, settings: Settings) -> Generator[Browser, None, None]:
    """Start the browser: launch() by default, connect_over_cdp() for the 'attach' profile."""
    if settings.is_cdp_connection:
        log.info("Attaching to running Chrome via CDP at %s", settings.cdp_url)
        try:
            started = playwright_instance.chromium.connect_over_cdp(settings.cdp_url)
        except Exception as error:  # noqa: BLE001 - re-raised with setup instructions
            raise RuntimeError(
                f"Could not connect to Chrome at {settings.cdp_url}. Start Chrome with "
                "--remote-debugging-port first (see README 'Bot protection / attach profile')."
            ) from error
    else:
        log.info("Launching %s (headless=%s)", settings.browser, settings.headless)
        started = getattr(playwright_instance, settings.browser).launch(
            headless=settings.headless, slow_mo=settings.slow_mo_ms
        )
    yield started
    # For CDP this only disconnects Playwright; the user's Chrome window stays open.
    started.close()


@pytest.fixture
def context(browser: Browser, settings: Settings, request: pytest.FixtureRequest) -> Generator[BrowserContext, None, None]:
    """Provide the test's context with tracing; attach trace, screenshot and URL on failure.

    launch: a fresh context per test (clean cookies and cart).
    cdp:    the attached Chrome's own profile context. A new context there would be an empty,
            incognito-like session without the profile's cookies, which eBay's bot protection blocks.
    """
    owns_context = not settings.is_cdp_connection
    if owns_context:
        test_context = browser.new_context(
            viewport={"width": settings.viewport_width, "height": settings.viewport_height},
            locale=settings.locale,
        )
    else:
        test_context = browser.contexts[0]
    pages_before = set(test_context.pages)
    test_context.set_default_timeout(settings.default_timeout_ms)
    test_context.set_default_navigation_timeout(settings.navigation_timeout_ms)
    test_context.tracing.start(screenshots=True, snapshots=True)

    yield test_context

    reports = request.node.stash.get(PHASE_REPORTS_KEY, {})
    failed = any(report.failed for report in reports.values())
    if failed:
        _attach_failure_artifacts(test_context, settings, request.node.name, pages_before)
    else:
        test_context.tracing.stop()

    if owns_context:
        test_context.close()
    else:
        # Close only the tabs this test opened; the user's Chrome window and tabs stay untouched.
        for opened_page in set(test_context.pages) - pages_before:
            opened_page.close()


@pytest.fixture
def page(context: BrowserContext) -> Page:
    """Open the main page (tab) of the test."""
    return context.new_page()


@pytest.fixture
def auth_flow(page: Page, settings: Settings) -> AuthFlow:
    """Build the authentication flow (skips the test if login mode has no credentials)."""
    if settings.is_login_mode and not (settings.username and settings.password):
        pytest.skip("auth_mode=login but EBAY_USERNAME / EBAY_PASSWORD are not set")
    return AuthFlow(page, settings)


@pytest.fixture
def search_flow(page: Page, settings: Settings) -> SearchFlow:
    """Build the search flow."""
    return SearchFlow(page, settings)


@pytest.fixture
def cart_flow(page: Page, settings: Settings) -> CartFlow:
    """Build the cart flow; in CDP mode empty the shared profile cart first (launch mode starts clean)."""
    flow = CartFlow(page, settings)
    if settings.is_cdp_connection:
        flow.empty_cart()
    return flow


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Store each phase's report on the test item so fixtures can detect failures."""
    report = yield
    item.stash.setdefault(PHASE_REPORTS_KEY, {})[report.when] = report
    return report


def _attach_failure_artifacts(
    context: BrowserContext, settings: Settings, test_name: str, pages_before: set[Page]
) -> None:
    """Save the Playwright trace and a screenshot + URL of every tab the test opened, and attach them to Allure."""
    safe_name = UNSAFE_CHARS_PATTERN.sub("_", test_name)
    settings.traces_dir.mkdir(parents=True, exist_ok=True)
    trace_path = settings.traces_dir / f"{safe_name}.zip"
    context.tracing.stop(path=str(trace_path))
    allure.attach.file(str(trace_path), name="playwright-trace", extension="zip")
    log.error("Test failed - trace saved to %s (open with: playwright show-trace)", trace_path)

    test_pages = [p for p in context.pages if p not in pages_before]
    for index, open_page in enumerate(test_pages):
        if open_page.is_closed():
            continue
        allure.attach(open_page.url, name=f"failure_url_tab_{index}", attachment_type=allure.attachment_type.URI_LIST)
        screenshot = open_page.screenshot(full_page=False, mask=mask_locators(open_page, PRIVATE_INFO_SELECTORS))
        allure.attach(screenshot, name=f"failure_screenshot_tab_{index}", attachment_type=allure.attachment_type.PNG)
