"""Open the Streamlit Community Cloud app and wake it up if it is asleep.

Run by .github/workflows/keep-alive.yml. The app address comes from the
APP_URL environment variable (repository variable STREAMLIT_APP_URL).
"""

import os
import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

WAKE_BUTTON = "Yes, get this app back up!"


def main() -> int:
    url = os.environ.get("APP_URL", "").strip()
    if not url:
        print("STREAMLIT_APP_URL is not set yet: nothing to do.")
        return 0

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(8_000)

        button = page.get_by_role("button", name=WAKE_BUTTON)
        if button.count() > 0:
            print("App was asleep: waking it up.")
            button.first.click()
            try:  # wait for the button to go away once the app restarts
                button.first.wait_for(state="detached", timeout=180_000)
            except PlaywrightTimeout:
                print("The wake-up button is still there after 3 minutes.")
                browser.close()
                return 1
            page.wait_for_timeout(15_000)
            print("App is back up.")
        else:
            page.wait_for_timeout(20_000)  # stay a little so the visit counts
            print("App is awake.")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
