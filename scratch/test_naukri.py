from playwright.sync_api import sync_playwright

def test():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-infobars",
            ]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            }
        )
        page = context.new_page()
        page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        try:
            page.goto("https://www.naukri.com/python-jobs", timeout=20000, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            print("Page title:", page.title())
            cards = page.query_selector_all(".srp-jobtuple-wrapper, .cust-job-tuple, [data-job-id]")
            print("Cards found:", len(cards))
            if cards:
                c = cards[0]
                t = c.query_selector("a.title")
                comp = c.query_selector("a.comp-name")
                print("Job:", t.inner_text() if t else "No title", "|", comp.inner_text() if comp else "No comp")
        except Exception as e:
            print("Error:", e)
        finally:
            browser.close()

if __name__ == "__main__":
    test()
