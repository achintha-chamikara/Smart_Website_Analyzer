from crawler.crawler import SmartCrawler
from detector.detector import detect_category, extract_keywords
from colorama import Fore, init

init(autoreset=True)

if __name__ == "__main__":
    print(Fore.CYAN + "\n  Welcome to Smart Website Analyzer!\n")
    url = input("  Enter website URL: ").strip()

    # Phase 1 - Crawl
    crawler = SmartCrawler(base_url=url, max_pages=30)
    results = crawler.crawl()
    crawler.save_results()

    # Phase 2 - Detect category
    print(Fore.CYAN + "  Analyzing website type...")
    detection = detect_category(results)

    print(Fore.CYAN + f"\n{'='*60}")
    print(Fore.CYAN + f"  Smart Detection Report")
    print(Fore.CYAN + f"{'='*60}")
    print(Fore.YELLOW + f"  Detected Category : {detection['category'].upper()}")
    print(Fore.YELLOW + f"  Confidence        : {detection['confidence']}%")

    print(Fore.CYAN + f"\n  Final Weighted Scores:")
    for cat, score in detection['final_scores'].items():
        bar = "█" * int(score / 2)
        print(Fore.GREEN + f"  {cat:<12} {bar} ({score})")

    print(Fore.CYAN + f"\n  Signal Breakdown:")
    print(Fore.WHITE + f"  {'Category':<12} {'Keywords':>10} {'URLs':>8} {'Schema':>8} {'Price/Date':>12}")
    print(Fore.WHITE + f"  {'-'*52}")
    for cat in ["food", "ecommerce", "blog"]:
        print(Fore.YELLOW + f"  {cat:<12}"
              + Fore.GREEN  + f"  {detection['keyword_scores'][cat]:>8}"
              + Fore.BLUE   + f"  {detection['url_scores'][cat]:>6}"
              + Fore.CYAN   + f"  {detection['schema_scores'][cat]:>6}"
              + Fore.WHITE  + f"  {detection['price_date_scores'][cat]:>10}")

    print(Fore.CYAN + f"\n  Top 10 Keywords:")
    keywords = extract_keywords(results, top_n=10)
    for word, count in keywords:
        bar = "░" * min(count, 30)
        print(Fore.YELLOW + f"  {word:<20} {bar} ({count})")

    print(Fore.CYAN + f"{'='*60}\n")