"""Open the Streamlit Community Cloud app, wake it up if it is asleep, and check
that the Quadrant page really loads.

Run by .github/workflows/keep-alive.yml. The app address comes from the APP_URL
environment variable (repository variable STREAMLIT_APP_URL).

Exit code 0 = the app is up and shows QUADRANT; 1 = something is wrong (the
GitHub run then shows a red cross and the reason).
"""

import os
import sys
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

WAKE_BUTTON = "Yes, get this app back up!"
APP_MARKER = "QUADRANT"          # brand name shown at the top of every page
ERROR_MARKERS = ('[data-testid="stException"]',)  # a Python error box in the app
LOAD_TIMEOUT_MS = 180_000         # a cold start can take a couple of minutes


def report(ok: bool, detail: str) -> None:
    """Print the result and add it to the run's summary page on GitHub."""
    print(f"{'OK' if ok else 'FAILED'} - {detail}")  # plain text: any console can print it
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        icon = "✅ Up" if ok else "❌ Failed"
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"### Quadrant keep-alive\n\n{icon} - {detail}\n\n"
                     f"App: {os.environ.get('APP_URL', '')}\n")


def fail(detail: str) -> int:
    print(f"::error::{detail}")  # shown as a red annotation on the run
    report(False, detail)
    return 1


def main() -> int:
    url = os.environ.get("APP_URL", "").strip()
    if not url:
        return fail("STREAMLIT_APP_URL is not set: add it in Settings > Secrets and "
                    "variables > Actions > Variables.")

    start = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        except PlaywrightTimeout:
            browser.close()
            return fail(f"{url} did not answer within 60 s.")
        page.wait_for_timeout(8_000)

        woke = False
        button = page.get_by_role("button", name=WAKE_BUTTON)
        if button.count() > 0:
            woke = True
            print("App was asleep: waking it up.")
            button.first.click()

        # The app itself runs in an iframe of the streamlit.app page.
        app = page.frame_locator("iframe").first
        try:
            app.get_by_text(APP_MARKER, exact=True).first.wait_for(timeout=LOAD_TIMEOUT_MS)
        except PlaywrightTimeout:
            browser.close()
            what = "after waking it" if woke else "on a normal visit"
            return fail(f"The app did not show the Quadrant page within "
                        f"{LOAD_TIMEOUT_MS // 1000} s {what}.")

        page.wait_for_timeout(15_000)  # let the page finish its first run
        errors = sum(app.locator(sel).count() for sel in ERROR_MARKERS)
        browser.close()

    seconds = time.time() - start
    if errors:
        return fail(f"The app loaded but shows {errors} Python error(s) on the dashboard.")
    report(True, f"{'woken up and ' if woke else ''}Quadrant loaded in {seconds:.0f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
