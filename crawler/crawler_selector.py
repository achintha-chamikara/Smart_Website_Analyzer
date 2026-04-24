"""
crawler_selector.py
-------------------
Automatically detects whether a website needs JS crawling or static crawling.

How it works:
    1. Tries static crawler first (fast, 5 pages)
    2. If pages crawled < 3 OR images found = 0 → switches to JS crawler
    3. Returns results from whichever crawler worked best

Usage:
    from crawler.crawler_selector import smart_crawl
    results = smart_crawl("https://www.dominos.lk", max_pages=30)
"""

from colorama import Fore, Style, init
init(autoreset=True)

# Thresholds for deciding to switch to JS crawler
MIN_PAGES_THRESHOLD  = 3    # if static crawler gets fewer than this → use JS
MIN_IMAGES_THRESHOLD = 1    # if no images found at all → use JS


def smart_crawl(base_url, max_pages=30):
    """
    Automatically pick the best crawler for the given URL.

    Parameters
    ----------
    base_url  : website URL to crawl
    max_pages : maximum pages to crawl

    Returns
    -------
    pages_data : list of dicts (same format from both crawlers)
    crawler    : the crawler instance used (to call .save_results() later)
    crawler_type: "static" or "js"
    """
    from crawler.crawler    import SmartCrawler
    from crawler.js_crawler import JSCrawler, health_check

    # ── Health check first ────────────────────────────────────────────────────
    print(Fore.CYAN + "  [AUTO] Running health check...")
    alive, status_code, reason = health_check(base_url)
    if not alive:
        print(Fore.RED + f"""
  ╔══════════════════════════════════════════════════╗
  ║           ❌ SITE UNREACHABLE                    ║
  ║                                                  ║
  ║  {reason:<48}║
  ║  Please check the URL and try again.             ║
  ╚══════════════════════════════════════════════════╝
        """)
        # Return empty result with a dummy crawler
        dummy = SmartCrawler(base_url=base_url, max_pages=1)
        return [], dummy, "static"
    print(Fore.GREEN + f"  [AUTO] Site reachable ✓ (HTTP {status_code})")

    print(Fore.CYAN + "\n  [AUTO] Testing with static crawler first (fast check)...")

    # ── Step 1: Quick static crawl (5 pages only as a test) ──────────────────
    test_crawler = SmartCrawler(base_url=base_url, max_pages=5)
    test_results = test_crawler.crawl()

    pages_found  = len(test_results)
    images_found = sum(len(p.get("images", [])) for p in test_results)

    print(Fore.YELLOW + f"  [AUTO] Static test: {pages_found} pages | {images_found} images")

    # ── Step 2: Decide which crawler to use ───────────────────────────────────
    needs_js = (
        pages_found  < MIN_PAGES_THRESHOLD or
        images_found < MIN_IMAGES_THRESHOLD
    )

    if not needs_js:
        # Static crawler is working well — run full crawl
        print(Fore.GREEN + "  [AUTO] Static crawler sufficient ✓ Running full crawl...")
        full_crawler = SmartCrawler(base_url=base_url, max_pages=max_pages)
        results      = full_crawler.crawl()
        return results, full_crawler, "static"

    else:
        # Switch to JS crawler
        print(Fore.YELLOW + f"""
  ╔══════════════════════════════════════════════════╗
  ║      🔄 Switching to JS Crawler                  ║
  ║                                                  ║
  ║  Static crawler result was weak:                 ║
  ║  Pages  : {pages_found:<3} (need ≥ {MIN_PAGES_THRESHOLD})                        ║
  ║  Images : {images_found:<3} (need ≥ {MIN_IMAGES_THRESHOLD})                        ║
  ║                                                  ║
  ║  This site likely uses JavaScript rendering.     ║
  ║  Switching to Selenium for better results.       ║
  ╚══════════════════════════════════════════════════╝
        """)

        js_crawler = JSCrawler(base_url=base_url, max_pages=max_pages, wait_seconds=3)
        results    = js_crawler.crawl()
        return results, js_crawler, "js"