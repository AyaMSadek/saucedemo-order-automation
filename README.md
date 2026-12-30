# SauceDemo Order Automation

An end-to-end browser automation of a complete purchase on the public
[SauceDemo](https://www.saucedemo.com/) storefront, orchestrated with Prefect.
The flow signs in, adds the two products named in the assignment, completes checkout,
downloads the order PDF that the site itself generates, emails that PDF as an attachment,
and logs out. Every step is a Prefect task state, so the run is visible in the Prefect dashboard
while it happens and after it finishes.

## The flow

| Task | Assignment steps | What it does |
| --- | --- | --- |
| 1. Login | 1-4 | Opens the site, submits the credentials, waits for the inventory page |
| 2. Place Order | 5-14, 21-22 | Adds both products via the product pages, opens the cart, checks out, fills the customer details, finishes the order, confirms the confirmation page |
| 3. Download PDF | 15-17 | Clicks *Generate PDF order* and captures the browser download to `output/order_pdfs` |
| 4. Send Email | 18-20 | Builds the message, attaches the PDF, sends it over SMTP |
| 5. Logout | 24-25 | Opens the menu, logs out |
| — | 26 | Browser and context are closed in the flow's `finally` block |

## Layout

```
run.py          entry point: python run.py
flow.py         the Prefect flow and its five tasks
pages.py        one class per page, holding that page's locators and actions
browser.py      browser/context lifecycle and failure screenshots
mailer.py       MIME message construction and SMTP delivery
config.py       reads and validates settings from .env
requirements.txt pinned library versions
.env.example    settings template (no secrets)
```

## Design notes

- **Selectors live in one place.** Each page of the site has a class in `pages.py`. When a page changes,
  one file changes and the flow is untouched.
- **Retries are per task, and one task deliberately has none.** Login, PDF download and email retry
  (2, 2 and 2 attempts); Logout retries once. Place Order has `retries=0` because a retry after a
  successful submission could create a second order. That is a business rule, not an oversight, and it
  is stated in the task docstring.
- **The PDF is the site's own artefact.** It is captured with `page.expect_download()` and saved with
  `download.save_as()`, which requires the browser context to be created with `accept_downloads=True`.
  Nothing is generated locally, so the file under test is the one the application produced.
- **Configuration is validated at startup.** `config.py` reads `.env`, raises a named error for a missing
  or malformed value (`ConfigError: The variable EMAIL_TO is missing...`), and parses integers and booleans
  rather than trusting raw strings. No secret or path is hard-coded in the code.
- **Secrets stay out of the repository.** `.env` is listed in `.gitignore` alongside `.venv/`,
  `__pycache__/` and `output/`. The code logs the recipient and the attachment size, never the password.
- **Failures are visible, not silent.** Any exception takes a screenshot into `output/screenshots`, the run
  is marked Failed in the dashboard, and the browser is closed in `finally` so a failed run does not leave
  a process behind.
- **Caching is disabled** (`cache_policy=NO_CACHE`) so that a rerun actually re-executes the tasks instead
  of replaying a cached result.

## Running it

Prerequisites: Python 3.12, an SMTP account (a Mailtrap sandbox is enough for a local run).

```bash
python -m venv .venv
.venv\Scripts\activate          # source .venv/bin/activate on macOS or Linux
pip install -r requirements.txt
playwright install chromium
copy .env.example .env          # then fill in the SMTP settings
prefect server start            # leave this terminal running
prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api
python run.py
```

The PDF lands in `output/order_pdfs`, failure screenshots in `output/screenshots`, and the run appears at
<http://127.0.0.1:4200> under Runs.

