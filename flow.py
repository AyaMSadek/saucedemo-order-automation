"""
flow.py
=======
The Prefect flow and the 5 tasks required by the test case.

Order of execution:
    Login -> Place Order -> Download PDF -> Send Email -> Logout

"""

from __future__ import annotations

from pathlib import Path

from prefect import flow, task
from prefect.cache_policies import NO_CACHE
from prefect.logging import get_run_logger

import pages
from browser import BrowserSession
from config import Settings, load_settings
from mailer import send_order_email


# ---------------------------------------------------------------------------
# Task 1 - Login
# ---------------------------------------------------------------------------
@task(name="Task 1 - Login", retries=2, retry_delay_seconds=[10, 30], cache_policy=NO_CACHE)
def login_task(session: BrowserSession, settings: Settings) -> str:
    """Steps 1-4: open SauceDemo, type the login details, and click Login."""
    logger = get_run_logger()
    logger.info("Steps 1-4: opening %s and signing in", settings.base_url)

    page = session.require_page()
    login_page = pages.LoginPage(page, settings.base_url)
    login_page.open()
    login_page.submit_credentials(settings.username, settings.password)

    logger.info("Signed in as %s, landed on %s", settings.username, page.url)
    return page.url


# ---------------------------------------------------------------------------
# Task 2 - Place Order  (no retries on purpose)
# ---------------------------------------------------------------------------
@task(name="Task 2 - Place Order", retries=0, cache_policy=NO_CACHE)
def place_order_task(session: BrowserSession, settings: Settings) -> dict:
    """
    Steps 5-14 and 21-22: add both products, the cart, checkout, and the order confirmation.

    No retries on purpose: if this step ran again after the order was placed,
    a second order could be created. A failure here must stop the flow and show up in the dashboard.
    """
    logger = get_run_logger()
    page = session.require_page()
    inventory = pages.InventoryPage(page)

    logger.info("Steps 5-7: selecting %r, adding it to the cart, back to products", pages.PRODUCT_ONE)
    inventory.open_product(pages.PRODUCT_ONE)
    inventory.add_to_cart()
    inventory.back_to_products()

    logger.info("Steps 8-9: selecting %r and adding it to the cart", pages.PRODUCT_TWO)
    inventory.open_product(pages.PRODUCT_TWO)
    inventory.add_to_cart()

    logger.info("Step 10: opening the shopping cart")
    inventory.open_cart()

    cart = pages.CartPage(page)
    items = cart.item_names()
    logger.info("Cart contains %d items: %s", len(items), ", ".join(items))
    if len(items) != 2:
        raise RuntimeError(f"The cart should hold 2 products, but it holds: {items}")

    logger.info("Step 11: clicking Checkout")
    cart.checkout()

    logger.info("Steps 12-13: filling customer details and continuing")
    checkout = pages.CheckoutPage(page)
    checkout.fill_customer(
        settings.customer_first_name,
        settings.customer_last_name,
        settings.customer_postal_code,
    )
    checkout.continue_to_overview()
    total = checkout.order_total()
    logger.info("Order overview shown, %s", total)

    logger.info("Step 14: clicking Finish to place the order")
    checkout.finish()

    logger.info("Steps 21-22: order confirmation page displayed")
    complete = pages.OrderCompletePage(page)
    confirmation = complete.confirmation_text()
    logger.info("Confirmation text: %s", confirmation)

    return {"confirmation": confirmation, "items": items, "total": total}


# ---------------------------------------------------------------------------
# Task 3 - Download PDF
# ---------------------------------------------------------------------------
@task(name="Task 3 - Download PDF", retries=2, retry_delay_seconds=[5, 15], cache_policy=NO_CACHE)
def download_pdf_task(session: BrowserSession, settings: Settings) -> str:
    """
    Steps 15-17: click "Generate PDF order", capture the download,
    and save the file to the folder set in .env.
    """
    logger = get_run_logger()
    page = session.require_page()
    complete = pages.OrderCompletePage(page)

    logger.info('Steps 15-16: clicking "Generate PDF order" and capturing the download')
    download = complete.generate_and_download_pdf()
    filename = download.suggested_filename

    target = settings.pdf_output_dir / filename
    target.parent.mkdir(parents=True, exist_ok=True)

    logger.info("Step 17: saving the PDF to %s", target)
    download.save_as(str(target))

    if not target.is_file():
        raise RuntimeError(f"The file is not there after saving: {target}")
    size = target.stat().st_size
    with target.open("rb") as handle:
        header = handle.read(5)
    if header != b"%PDF-":
        raise RuntimeError(f"The saved file is not a valid PDF (first 5 bytes: {header!r})")

    logger.info("PDF downloaded from the application: %s (%d bytes)", target.name, size)
    return str(target)


# ---------------------------------------------------------------------------
# Task 4 - Send Email
# ---------------------------------------------------------------------------
@task(name="Task 4 - Send Email", retries=2, retry_delay_seconds=[10, 30], cache_policy=NO_CACHE)
def send_email_task(settings: Settings, pdf_path: str) -> str:
    """Steps 18-20: build the email, attach the PDF, and send it."""
    logger = get_run_logger()
    path = Path(pdf_path)
    logger.info(
        "Steps 18-20: emailing %s with attachment %s (%d bytes)",
        settings.email_to,
        path.name,
        path.stat().st_size,
    )
    message_id = send_order_email(settings, path)
    logger.info("Email accepted by %s:%d, Message-ID %s", settings.smtp_host, settings.smtp_port, message_id)
    return message_id


# ---------------------------------------------------------------------------
# Task 5 - Logout
# ---------------------------------------------------------------------------
@task(name="Task 5 - Logout", retries=1, retry_delay_seconds=[5], cache_policy=NO_CACHE)
def logout_task(session: BrowserSession, settings: Settings) -> bool:
    """Steps 24-25: open the menu and click Logout."""
    logger = get_run_logger()
    page = session.require_page()
    logger.info("Steps 24-25: opening the application menu and clicking Logout")
    pages.AppMenu(page).logout()

    login_page = pages.LoginPage(page, settings.base_url)
    if not login_page.is_displayed():
        raise RuntimeError("After Logout we should be back on the login page, but the Login button is not visible")
    logger.info("Logged out, back on the login page: %s", page.url)
    return True


# ---------------------------------------------------------------------------
# The flow
# ---------------------------------------------------------------------------
@flow(name="SauceDemo Order Processing", log_prints=True)
def order_processing_flow() -> str:
    """
    Runs the 5 tasks in order and returns the PDF path.
    If any task fails, the ones after it do not run, and the flow shows as Failed in the dashboard.
    """
    logger = get_run_logger()
    settings = load_settings()
    logger.info("PDF output folder: %s", settings.pdf_output_dir)

    session = BrowserSession(settings)
    try:
        session.start()
        logger.info("Browser opened (headless=%s)", settings.headless)

        login_task(session, settings)
        order = place_order_task(session, settings)
        pdf_path = download_pdf_task(session, settings)
        message_id = send_email_task(settings, pdf_path)
        logout_task(session, settings)

        logger.info(
            "Finished. Total %s | PDF %s | Message-ID %s",
            order["total"],
            pdf_path,
            message_id,
        )
        return pdf_path

    except Exception:
        screenshot = session.screenshot("flow-failure")
        if screenshot is not None:
            logger.error("Run failed. Screenshot saved to %s", screenshot)
        else:
            logger.error("Run failed and no screenshot could be taken.")
        raise

    finally:
        session.stop()
        logger.info("Step 26: browser closed")
