"""Pytest fixtures, browser factory and reporting hooks.

Responsible for:
    Test setup/teardown only: loading Settings, starting the browser (the
    ONLY place that knows about ``launch()`` vs. ``connect_over_cdp()``),
    giving each test its browser context (launch: a fresh context, so a
    clean cart; cdp: the attached Chrome's own profile context, shared by
    all tests, with the cart emptied before each test), Playwright tracing,
    building the flow objects, and on failure attaching the trace, a
    screenshot and the current URL to Allure. Cleanup (closing the context or
    the test's tabs) always runs, even if saving the failure artifacts fails.

Must NOT:
    Contain locators, business logic, or test assertions.

Uses layers:
    config (load_settings); flows (AuthFlow, SearchFlow, CartFlow); utils (logger, safe_name);
    pages.base_page (BasePage.screenshot, for masked failure screenshots).
"""
from __future__ import annotations

from collections.abc import Generator

import allure
import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from config.settings import Settings, load_settings
from flows.auth_flow import AuthFlow
from flows.cart_flow import CartFlow
from flows.search_flow import SearchFlow
from pages.base_page import BasePage
from utils.logger import configure_logging, get_logger
from utils.screenshot import safe_name

PHASE_REPORTS_KEY: pytest.StashKey[dict[str, pytest.TestReport]] = pytest.StashKey()
# A failure screenshot is best effort: a tab that cannot be captured quickly is skipped, so teardown never hangs.
FAILURE_SCREENSHOT_TIMEOUT_MS: int = 5000
log = get_logger("conftest")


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
    try:
        if failed:
            _attach_failure_artifacts(test_context, settings, request.node.name, pages_before)
        else:
            test_context.tracing.stop()
    finally:
        if owns_context:
            test_context.close()
        else:
            # Close only the tabs this test opened; the user's Chrome window and tabs stay untouched.
            for opened_page in set(test_context.pages) - pages_before:
                if not opened_page.is_closed():
                    opened_page.close()


@pytest.fixture
def page(context: BrowserContext) -> Page:
    """Open the main page (tab) of the test."""
    return context.new_page()


@pytest.fixture
def auth_flow(page: Page, settings: Settings) -> AuthFlow:
    """Build the authentication flow (it fails fast with AuthError if login mode has no credentials)."""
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
    """Save the Playwright trace and a screenshot + URL of every tab the test opened, and attach them to Allure.

    Best effort: a tab that cannot be captured (crashed, hanging) is logged and skipped, so one broken
    tab does not hide the others or the original test failure.
    """
    settings.traces_dir.mkdir(parents=True, exist_ok=True)
    trace_path = settings.traces_dir / f"{safe_name(test_name, fallback='test')}.zip"
    context.tracing.stop(path=str(trace_path))
    allure.attach.file(str(trace_path), name="playwright-trace", extension="zip")
    log.error("Test failed - trace saved to %s (open with: playwright show-trace)", trace_path)

    test_pages = [p for p in context.pages if p not in pages_before]
    for index, open_page in enumerate(test_pages):
        if open_page.is_closed():
            continue
        try:
            allure.attach(open_page.url, name=f"failure_url_tab_{index}",
                          attachment_type=allure.attachment_type.URI_LIST)
            # A background tab of the attached (headed) Chrome may not render, and its screenshot then times out.
            open_page.bring_to_front()
            # BasePage.screenshot masks the private delivery-location elements, like every other screenshot.
            BasePage(open_page, settings).screenshot(f"failure_screenshot_tab_{index}",
                                                     timeout_ms=FAILURE_SCREENSHOT_TIMEOUT_MS)
        except PlaywrightError as error:
            log.warning("Could not capture failure screenshot of tab %d (%s): %s",
                        index, open_page.url, str(error).splitlines()[0] if str(error) else type(error).__name__)
