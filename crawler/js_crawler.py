"""
js_crawler.py
-------------
Selenium-based crawler for JavaScript-heavy websites.
Outputs EXACTLY the same format as SmartCrawler (crawler.py)
so the rest of the system works without any changes.

When to use:
    - Site crawled only 1-3 pages with static crawler
    - Images not found despite site having images
    - JS-heavy sites (React, Vue, Angular, etc.)
    - Sites like Daraz, Dominos, etc.

Usage:
    from crawler.js_crawler import JSCrawler
    crawler = JSCrawler(base_url="https://www.dominos.lk", max_pages=30)
    results = crawler.crawl()
"""

import time
import json
import random
import requests
import urllib3
from datetime import datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from colorama import Fore, Style, init
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
init(autoreset=True)

# ── User-agent rotation pool ──────────────────────────────────────────────────
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
]


def health_check(url, timeout=8):
    """
    Quick HTTP HEAD request to verify site is reachable before crawling.
    Returns (is_alive, status_code, reason)
    """
    try:
        resp = requests.head(
            url, timeout=timeout, verify=False,
            headers={"User-Agent": random.choice(USER_AGENTS)},
            allow_redirects=True,
        )
        alive = resp.status_code < 500
        return alive, resp.status_code, "OK" if alive else f"HTTP {resp.status_code}"
    except requests.exceptions.ConnectionError:
        return False, 0, "Connection refused — site may be down"
    except requests.exceptions.Timeout:
        return False, 0, "Timed out — site is too slow or unreachable"
    except Exception as e:
        return False, 0, str(e)


class JSCrawler:
    def __init__(self, base_url, max_pages=30, wait_seconds=5):
        """
        Parameters
        ----------
        base_url     : starting URL to crawl
        max_pages    : maximum pages to crawl (default 30)
        wait_seconds : seconds to wait for JS to render per page (default 3)
        """
        self.base_url     = base_url
        self.domain       = urlparse(base_url).netloc
        self.max_pages    = max_pages
        self.wait_seconds = wait_seconds
        self.visited      = set()
        self.pages_data   = []
        self.driver       = None

    # ── Browser setup ─────────────────────────────────────────────────────────
    def _start_browser(self):
        """Start headless Chrome browser."""
        print(Fore.CYAN + "  [JS] Starting headless Chrome browser...")

        options = Options()
        options.add_argument("--headless")                  # run without opening window
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        # SSL fixes — same as requests verify=False
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors")
        options.add_argument("--allow-insecure-localhost")
        options.add_argument("--disable-web-security")
        # Pick a random user agent for this session
        ua = random.choice(USER_AGENTS)
        options.add_argument(f"user-agent={ua}")
        print(Fore.CYAN + f"  [JS] User-agent: ...{ua[-40:]}")

        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        self.driver.set_page_load_timeout(30)
        print(Fore.GREEN + "  [JS] Browser ready ✓")

    def _stop_browser(self):
        """Close browser cleanly."""
        if self.driver:
            self.driver.quit()
            self.driver = None
            print(Fore.CYAN + "  [JS] Browser closed.")

    # ── URL validation ────────────────────────────────────────────────────────
    def is_valid_url(self, url):
        parsed = urlparse(url)
        return (
            parsed.scheme in ["http", "https"]
            and parsed.netloc == self.domain
            and bool(parsed.netloc)
        )

    # ── Page parsing ──────────────────────────────────────────────────────────
    def _parse_rendered_html(self, html, url):
        """
        Parse fully rendered HTML (after JS execution).
        Returns same format as SmartCrawler.parse_html()
        """
        soup = BeautifulSoup(html, "html.parser")

        # ── Links ─────────────────────────────────────────────────────────────
        links = []
        for a in soup.find_all("a", href=True):
            full_url = urljoin(url, a["href"])
            if self.is_valid_url(full_url):
                links.append(full_url)

        # ── Images (now works because JS has rendered them) ───────────────────
        images = []
        seen_srcs = set()

        # 1. og:image and twitter:image — NOW CONVERTED TO ABSOLUTE
        for meta in soup.find_all("meta"):
            prop    = meta.get("property", "") or meta.get("name", "")
            content = meta.get("content", "").strip()
            if prop in ("og:image", "twitter:image", "og:image:url") and content:
                # Convert relative URL to absolute using current page URL
                full_src = urljoin(url, content)
                # Skip data: URIs and tiny base64
                if full_src.startswith("data:"):
                    continue
                if full_src.startswith("http") and full_src not in seen_srcs:
                    images.append({"src": full_src, "source": "og_meta"})
                    seen_srcs.add(full_src)

        # 2. Regular <img> tags with lazy-load fallbacks
        for img in soup.find_all("img"):
            src = (
                img.get("src") or
                img.get("data-src") or
                img.get("data-lazy-src") or
                img.get("data-original") or
                img.get("data-image") or
                ""
            )
            if src and not src.startswith("data:"):
                full_src = urljoin(url, src)
                if full_src.startswith("http") and full_src not in seen_srcs:
                    images.append({"src": full_src, "source": "img_tag"})
                    seen_srcs.add(full_src)

        # Optional debug: print found image URLs
        if images:
            print(Fore.MAGENTA + f"    [DEBUG] Found {len(images)} images on this page")
            # Uncomment next line to see exact URLs (can be verbose)
            # for img in images[:3]: print(f"      {img['src']}")

        # ── Meta tags ─────────────────────────────────────────────────────────
        meta_desc = ""
        meta_tag  = soup.find("meta", attrs={"name": "description"})
        if meta_tag:
            meta_desc = meta_tag.get("content", "")

        meta_keywords = ""
        meta_kw = soup.find("meta", attrs={"name": "keywords"})
        if meta_kw:
            meta_keywords = meta_kw.get("content", "")

        # ── Title ─────────────────────────────────────────────────────────────
        title = "No Title"
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

        # ── Full text ─────────────────────────────────────────────────────────
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        full_text = soup.get_text(" ", strip=True)

        return {
            "title"                : title,
            "meta_description"     : meta_desc,
            "meta_keywords"        : meta_keywords,
            "word_count"           : len(full_text.split()),
            "image_count"          : len(images),
            "images"               : images,           # actual image list for CLIP
            "internal_links"       : list(set(links)),
            "internal_links_count" : len(set(links)),
            "h1_tags"              : [h.get_text(strip=True) for h in soup.find_all("h1")],
            "h2_tags"              : [h.get_text(strip=True) for h in soup.find_all("h2")],
            "h3_tags"              : [h.get_text(strip=True) for h in soup.find_all("h3")],
            "full_text"            : full_text[:5000],
        }, list(set(links))

    def _dismiss_popups(self):
        """Try to close cookie banners, location popups, modals."""
        dismiss_texts = [
            "accept", "agree", "close", "dismiss", "no thanks",
            "continue", "got it", "ok", "allow", "confirm"
        ]
        try:
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            for btn in buttons:
                txt = btn.text.strip().lower()
                if any(d in txt for d in dismiss_texts):
                    btn.click()
                    time.sleep(0.5)
                    break
        except Exception:
            pass

        # Also try pressing Escape to close modals
        try:
            from selenium.webdriver.common.keys import Keys
            self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        except Exception:
            pass

    # ── Single page fetch ─────────────────────────────────────────────────────
    def _get_page_info(self, url):
        """
        Load a page with Selenium, wait for JS to render, then parse.
        Returns same format as SmartCrawler.get_page_info()
        """
        try:
            start_time = time.time()
            self.driver.get(url)

            # Wait for body to load
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            # Extra wait for JS rendering
            time.sleep(self.wait_seconds)

            # Try to dismiss popups/modals/cookie banners
            self._dismiss_popups()
            time.sleep(1)

            # Scroll slowly to trigger lazy loading
            self.driver.execute_script("window.scrollTo(0, 300);")
            time.sleep(0.5)
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/3);")
            time.sleep(0.5)
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
            time.sleep(0.5)
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
            # Scroll back up — some sites load header content on scroll up
            self.driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(0.5)

            load_time = round(time.time() - start_time, 2)

            # Get fully rendered HTML
            html = self.driver.page_source

            # Also extract visible text directly from browser
            # This catches text that BeautifulSoup might miss in SPAs
            try:
                visible_text = self.driver.execute_script(
                    "return document.body.innerText;"
                )
            except Exception:
                visible_text = ""

            parsed, links = self._parse_rendered_html(html, url)

            # Merge visible text into full_text for better keyword detection
            if visible_text:
                combined = parsed["full_text"] + " " + visible_text[:3000]
                parsed["full_text"]  = combined[:5000]
                parsed["word_count"] = len(combined.split())

            page_info = {
                "url"              : url,
                "status_code"      : 200,
                "load_time_seconds": load_time,
                "crawled_at"       : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                **parsed,
            }

            return page_info, links

        except Exception as e:
            print(Fore.RED + f"  [JS ERROR] {url} → {e}")
            return None, []

    # ── Main crawl ────────────────────────────────────────────────────────────
    def crawl(self):
        print(Fore.CYAN + f"\n{'='*60}")
        print(Fore.CYAN + f"   Smart Website Analyzer — JS Crawler")
        print(Fore.CYAN + f"{'='*60}")
        print(Fore.YELLOW + f"   Target   : {self.base_url}")
        print(Fore.YELLOW + f"   Max Pages: {self.max_pages}")
        print(Fore.YELLOW + f"   JS Wait  : {self.wait_seconds}s per page")
        print(Fore.CYAN + f"{'='*60}\n")

        try:
            # ── Health check before starting browser ──────────────────────────
            print(Fore.CYAN + "  [JS] Running health check...")
            alive, status_code, reason = health_check(self.base_url)
            if not alive:
                print(Fore.RED + f"""
  ╔══════════════════════════════════════════════════╗
  ║           ❌ SITE UNREACHABLE                    ║
  ║                                                  ║
  ║  {reason:<48}║
  ║  Status: {str(status_code):<45}║
  ║                                                  ║
  ║  Please check the URL and try again.             ║
  ╚══════════════════════════════════════════════════╝
                """)
                return self.pages_data
            print(Fore.GREEN + f"  [JS] Health check passed ✓ (HTTP {status_code})")

            self._start_browser()
            queue = [self.base_url]

            while queue and len(self.visited) < self.max_pages:
                url = queue.pop(0)
                if url in self.visited:
                    continue
                self.visited.add(url)

                print(
                    Fore.GREEN + f"  [Crawling {len(self.visited)}/{self.max_pages}] "
                    + Style.RESET_ALL + url
                )

                page_info, links = self._get_page_info(url)

                if page_info:
                    self.pages_data.append(page_info)
                    img_count = page_info.get("image_count", 0)
                    print(Fore.YELLOW + f"    → {page_info['word_count']} words | "
                          f"{img_count} images | "
                          f"{page_info['internal_links_count']} links | "
                          f"{page_info['load_time_seconds']}s")

                    for link in links:
                        if link not in self.visited and link not in queue:
                            queue.append(link)

        finally:
            self._stop_browser()

        print(Fore.CYAN + f"\n{'='*60}")
        print(Fore.GREEN + f"  JS Crawling Complete!")
        print(Fore.YELLOW + f"  Total Pages Crawled: {len(self.pages_data)}")
        total_images = sum(p.get("image_count", 0) for p in self.pages_data)
        print(Fore.YELLOW + f"  Total Images Found : {total_images}")
        print(Fore.CYAN + f"{'='*60}\n")

        return self.pages_data

    def save_results(self):
        """Same as SmartCrawler.save_results()"""
        filepath = "data/crawl_results.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.pages_data, f, indent=4, ensure_ascii=False)
        print(Fore.GREEN + f"  Results saved → {filepath}\n")