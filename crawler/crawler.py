import requests
import urllib3
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import time
import json
from datetime import datetime
from colorama import Fore, Style, init

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
init(autoreset=True)

class SmartCrawler:
    def __init__(self, base_url, max_pages=30):
        self.base_url   = base_url
        self.domain     = urlparse(base_url).netloc
        self.max_pages  = max_pages
        self.visited    = set()
        self.pages_data = []

    def is_valid_url(self, url):
        parsed = urlparse(url)
        return (
            parsed.scheme in ["http", "https"]
            and parsed.netloc == self.domain
            and bool(parsed.netloc)
        )

    def parse_html(self, html, url):
        soup = BeautifulSoup(html, "html.parser")

        links = []
        for a in soup.find_all("a", href=True):
            full_url = urljoin(url, a["href"])
            if self.is_valid_url(full_url):
                links.append(full_url)

        images = [
            urljoin(url, img["src"])
            for img in soup.find_all("img", src=True)
        ]

        meta_desc = ""
        meta_tag  = soup.find("meta", attrs={"name": "description"})
        if meta_tag:
            meta_desc = meta_tag.get("content", "")

        meta_keywords = ""
        meta_kw = soup.find("meta", attrs={"name": "keywords"})
        if meta_kw:
            meta_keywords = meta_kw.get("content", "")

        title = "No Title"
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        full_text = soup.get_text(" ", strip=True)

        return {
            "title"                : title,
            "meta_description"     : meta_desc,
            "meta_keywords"        : meta_keywords,
            "word_count"           : len(full_text.split()),
            "image_count"          : len(images),
            "internal_links"       : list(set(links)),
            "internal_links_count" : len(set(links)),
            "h1_tags"              : [h.get_text(strip=True) for h in soup.find_all("h1")],
            "h2_tags"              : [h.get_text(strip=True) for h in soup.find_all("h2")],
            "h3_tags"              : [h.get_text(strip=True) for h in soup.find_all("h3")],
            "full_text"            : full_text[:5000],
        }, list(set(links))

    def get_page_info(self, url):
        try:
            start_time = time.time()
            response   = requests.get(url, timeout=10, verify=False, headers={
                "User-Agent"      : "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
                "Accept-Language" : "en-US,en;q=0.9",
            })
            response.raise_for_status()
            load_time = round(time.time() - start_time, 2)

            parsed, links = self.parse_html(response.text, url)

            page_info = {
                "url"              : url,
                "status_code"      : response.status_code,
                "load_time_seconds": load_time,
                "crawled_at"       : datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                **parsed
            }

            return page_info, links

        except requests.exceptions.Timeout:
            print(Fore.RED + f"  [TIMEOUT] {url}")
            return None, []
        except requests.exceptions.RequestException as e:
            print(Fore.RED + f"  [ERROR] {url} → {e}")
            return None, []
        except Exception as e:
            print(Fore.RED + f"  [ERROR] {url} → {e}")
            return None, []

    def crawl(self):
        print(Fore.CYAN + f"\n{'='*60}")
        print(Fore.CYAN + f"   Smart Website Analyzer — Crawler")
        print(Fore.CYAN + f"{'='*60}")
        print(Fore.YELLOW + f"   Target   : {self.base_url}")
        print(Fore.YELLOW + f"   Max Pages: {self.max_pages}")
        print(Fore.CYAN + f"{'='*60}\n")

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
            page_info, links = self.get_page_info(url)
            if page_info:
                self.pages_data.append(page_info)
                for link in links:
                    if link not in self.visited and link not in queue:
                        queue.append(link)
            time.sleep(0.5)

        print(Fore.CYAN + f"\n{'='*60}")
        print(Fore.GREEN + f"  Crawling Complete!")
        print(Fore.YELLOW + f"  Total Pages Crawled: {len(self.pages_data)}")
        print(Fore.CYAN + f"{'='*60}\n")

        return self.pages_data

    def save_results(self):
        filepath = "data/crawl_results.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.pages_data, f, indent=4, ensure_ascii=False)
        print(Fore.GREEN + f"  Results saved → {filepath}\n")