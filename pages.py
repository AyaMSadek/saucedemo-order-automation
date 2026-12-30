"""
pages.py
========
Every page in SauceDemo gets a small class that holds its own steps.
The point is that the selectors live in one place: if the site changes,
you edit one spot instead of hunting through the whole project.
"""

from __future__ import annotations

from playwright.sync_api import Download, Page

# The products required by the test case, in order.
PRODUCT_ONE = "Sauce Labs Backpack"
PRODUCT_TWO = "Sauce Labs Bike Light"


class LoginPage:
    """Steps 1-4: open the site, type the username and password, and click Login."""

    def __init__(self, page: Page, base_url: str) -> None:
        self.page = page
        self.base_url = base_url

    def open(self) -> None:
        self.page.goto(self.base_url, wait_until="domcontentloaded")

    def submit_credentials(self, username: str, password: str) -> None:
        self.page.fill("#user-name", username)
        self.page.fill("#password", password)
        self.page.click("#login-button")
        self.page.wait_for_selector(".inventory_list")

    def is_displayed(self) -> bool:
        return self.page.is_visible("#login-button")


class InventoryPage:
    """Steps 5-9: open a product, add it to the cart, and go back to the products."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def open_product(self, product_name: str) -> None:
        self.page.locator(".inventory_item", has_text=product_name).locator("a").first.click()
        self.page.wait_for_selector("#add-to-cart")

    def add_to_cart(self) -> None:
        self.page.click("#add-to-cart")
        self.page.wait_for_selector(".shopping_cart_badge")

    def back_to_products(self) -> None:
        self.page.click("#back-to-products")
        self.page.wait_for_selector(".inventory_list")

    def open_cart(self) -> None:
        self.page.click(".shopping_cart_link")
        self.page.wait_for_selector(".cart_list")


class CartPage:
    """Steps 10-11: open the cart and click Checkout."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def item_names(self) -> list[str]:
        return [el.inner_text().strip() for el in self.page.query_selector_all(".inventory_item_name")]

    def checkout(self) -> None:
        self.page.click("#checkout")
        self.page.wait_for_selector("#first-name")


class CheckoutPage:
    """Steps 12-14: customer details, Continue, then Finish."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def fill_customer(self, first_name: str, last_name: str, postal_code: str) -> None:
        self.page.fill("#first-name", first_name)
        self.page.fill("#last-name", last_name)
        self.page.fill("#postal-code", postal_code)

    def continue_to_overview(self) -> None:
        self.page.click("#continue")
        self.page.wait_for_selector("#finish")

    def order_total(self) -> str:
        element = self.page.query_selector(".summary_total_label")
        return element.inner_text().strip() if element else ""

    def finish(self) -> None:
        self.page.click("#finish")
        self.page.wait_for_selector(".complete-header")


class OrderCompletePage:
    """Steps 15-17 and 21-23: the confirmation page, downloading the PDF, and going back home."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def confirmation_text(self) -> str:
        header = self.page.query_selector(".complete-header")
        if header is None:
            raise RuntimeError("The order confirmation page is not displayed, .complete-header is missing")
        return header.inner_text().strip()

    def generate_and_download_pdf(self) -> Download:
        """
        Clicks the "Generate PDF order" button and captures the download it produces.
        """
        with self.page.expect_download() as download_info:
            self.page.click("#generate-pdf-order")
        return download_info.value

    def back_home(self) -> None:
        self.page.click("#back-to-products")
        self.page.wait_for_selector(".inventory_list")


class AppMenu:
    """Steps 24-25: open the menu and click Logout."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def logout(self) -> None:
        self.page.click("#react-burger-menu-btn")
        self.page.wait_for_selector("#logout_sidebar_link", state="visible")
        self.page.click("#logout_sidebar_link")
        self.page.wait_for_selector("#login-button")
