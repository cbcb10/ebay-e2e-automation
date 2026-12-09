"""Component test of ProductPage.select_variants (offline: headless Chromium + local HTML, no network).

Responsible for:
    Verifying on a mock item page with both picker layouts (<select> and
    eBay's listbox button) that only visible, enabled, in-stock, non-
    placeholder values are offered to the chooser, that the chosen value is
    applied, and that the listbox is closed afterwards.

Must NOT:
    Hit the network or eBay.

Uses layers:
    pages (ProductPage).
"""
from __future__ import annotations

from collections.abc import Generator
from types import SimpleNamespace

import pytest
from playwright.sync_api import Page, Playwright

from pages.product_page import ProductPage

# A hidden option ("Silver") sits in the listbox like on the live page that triggered this test: offering it to
# the chooser made the click wait for an element that never becomes visible.
MOCK_ITEM_PAGE: str = """
<select class="x-msku__select-box" aria-label="Color">
  <option value="-1">- Select -</option><option value="g" disabled>Green</option>
  <option value="r">Red</option><option value="b">Blue (Out of stock)</option><option value="k">Black</option>
</select>
<div data-testid="x-msku-evo"><div class="listbox-button">
  <button class="listbox-button__control" aria-expanded="false">
    <span class="btn__label">colour:</span> <span class="btn__text">Select</span></button>
  <div class="listbox__options" style="display:none">
    <div role="option" style="display:none">Silver</div>
    <div role="option">- Select -</div><div role="option" aria-disabled="true">red</div>
    <div role="option">black</div><div role="option">white selected</div><div role="option">blue - Sold out</div>
  </div></div></div>
<script>
  const button = document.querySelector('.listbox-button__control');
  const panel = document.querySelector('.listbox__options');
  button.onclick = () => { button.setAttribute('aria-expanded', 'true'); panel.style.display = 'block'; };
  panel.querySelectorAll('[role=option]').forEach(option => option.onclick = () => {
    button.querySelector('.btn__text').textContent = option.textContent;
    button.setAttribute('aria-expanded', 'false');
    panel.style.display = 'none';
  });
</script>
"""
TIMEOUT_MS: int = 3000


@pytest.fixture
def mock_item_page(playwright_instance: Playwright) -> Generator[Page, None, None]:
    """Open the mock item page in a headless Chromium (no network)."""
    browser = playwright_instance.chromium.launch(headless=True)
    page = browser.new_page()
    page.set_default_timeout(TIMEOUT_MS)
    page.set_content(MOCK_ITEM_PAGE)
    yield page
    browser.close()


@pytest.mark.component
def test_only_visible_enabled_values_are_offered_and_applied(mock_item_page: Page) -> None:
    """Hidden, disabled, out-of-stock and placeholder values are never offered; the chosen ones are applied."""
    offered: dict[str, list[str]] = {}

    def choose_last(name: str, options: list[str]) -> str:
        offered[name] = options
        return options[-1]

    chosen = ProductPage(mock_item_page, SimpleNamespace()).select_variants(choose_last)  # type: ignore[arg-type]

    assert offered == {"Color": ["Red", "Black"], "colour": ["black", "white"]}
    assert chosen == {"Color": "Black", "colour": "white"}
    assert mock_item_page.eval_on_selector("select", "s => s.value") == "k"
    assert mock_item_page.get_attribute(".listbox-button__control", "aria-expanded") == "false"
