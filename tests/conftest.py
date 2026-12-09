"""Pytest fixtures and reporting hooks.

Responsible for:
    Test setup/teardown only: loading Settings, launching the browser,
    creating a fresh context per test (clean cart), starting Playwright
    tracing, building the flow objects, and on failure attaching the trace,
    a screenshot and the current URL to Allure.

Must NOT:
    Contain locators, business logic, or test assertions.

Uses layers:
    config (load_settings); flows (AuthFlow, SearchFlow, CartFlow); utils (logger).
"""
from __future__ import annotations

from collections.abc import Generator

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright

from config.settings import Settings
from flows.auth_flow import AuthFlow
from flows.cart_flow import CartFlow
from flows.search_flow import SearchFlow

PHASE_REPORTS_KEY: pytest.StashKey[dict[str, pytest.TestReport]] = pytest.StashKey()


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Load runtime settings once per session."""
    raise NotImplementedError


@pytest.fixture(scope="session")
def playwright_instance() -> Generator[Playwright, None, None]:
    """Start and stop the Playwright driver."""
    raise NotImplementedError


@pytest.fixture(scope="session")
def browser(playwright_instance: Playwright, settings: Settings) -> Generator[Browser, None, None]:
    """Launch the configured browser once per session."""
    raise NotImplementedError


@pytest.fixture
def context(browser: Browser, settings: Settings, request: pytest.FixtureRequest) -> Generator[BrowserContext, None, None]:
    """Create a fresh context per test with tracing; attach the trace on failure."""
    raise NotImplementedError


@pytest.fixture
def page(context: BrowserContext) -> Page:
    """Open the main page (tab) of the test."""
    raise NotImplementedError


@pytest.fixture
def auth_flow(page: Page, settings: Settings) -> AuthFlow:
    """Build the authentication flow."""
    raise NotImplementedError


@pytest.fixture
def search_flow(page: Page, settings: Settings) -> SearchFlow:
    """Build the search flow."""
    raise NotImplementedError


@pytest.fixture
def cart_flow(page: Page, settings: Settings) -> CartFlow:
    """Build the cart flow."""
    raise NotImplementedError


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Store each phase's report on the test item so fixtures can detect failures."""
    report = yield
    item.stash.setdefault(PHASE_REPORTS_KEY, {})[report.when] = report
    return report
