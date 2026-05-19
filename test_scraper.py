"""Quick manual test for the Instagram scraper. Run with: python test_scraper.py"""
from playwright.sync_api import sync_playwright

print("=" * 60)
print("Testing Playwright + Instagram Scrape")
print("=" * 60)

try:
    with sync_playwright() as p:
        print("\n[1/3] Launching headless Chromium...")
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={'width': 1280, 'height': 900},
            user_agent=(
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/122.0.0.0 Safari/537.36'
            ),
            locale='en-US',
        )
        page = context.new_page()

        print("[2/3] Navigating to @savespeechlessorg ...")
        page.goto(
            'https://www.instagram.com/savespeechlessorg/',
            wait_until='domcontentloaded',
            timeout=30000,
        )

        # Dismiss any popups
        try:
            page.keyboard.press('Escape')
        except Exception:
            pass

        print(f"      Page title: {page.title()}")

        print("[3/3] Looking for post links (article a[href*='/p/']) ...")
        try:
            page.wait_for_selector('article a[href*="/p/"]', timeout=15000)
            links = page.eval_on_selector_all(
                'article a[href*="/p/"]',
                'els => [...new Set(els.map(e => e.href))].slice(0, 6)'
            )
            print(f"\n✅ Found {len(links)} post links:")
            for url in links:
                print(f"   {url}")
        except Exception as e:
            print(f"❌ Could not find post links: {e}")
            print("   This may mean Instagram is blocking the scraper.")
            print("   Try running again or check if the profile is public.")

        browser.close()

except Exception as e:
    print(f"\n❌ Fatal error: {e}")
    import traceback
    traceback.print_exc()

print("\nDone.")
