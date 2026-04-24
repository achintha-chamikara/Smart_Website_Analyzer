from crawler.crawler_selector import smart_crawl
from crawler.crawler import SmartCrawler
from detector.smart_detector import smart_detect
from detector.detector import extract_keywords
from analyzer.analyzer import run_analysis
from colorama import Fore, init

init(autoreset=True)

def validate_db_matches_website(url, db_detection):
    print(Fore.CYAN + "\n  Cross checking database with website...")
    results, crawler, crawler_type = smart_crawl(url, max_pages=5)
    pub_det = smart_detect(results, verbose=False)

    db_cat  = db_detection["category"]
    pub_cat = pub_det["category"]

    print(Fore.YELLOW + f"  Website Category  : {pub_cat.upper()}")
    print(Fore.YELLOW + f"  Database Category : {db_cat.upper()}")

    if db_cat == pub_cat:
        print(Fore.GREEN + "  ✅ Database matches website — verified!\n")
        return True
    else:
        print(Fore.RED + f"""
  ╔══════════════════════════════════════════════════╗
  ║           ⚠️  MISMATCH DETECTED                  ║
  ║                                                  ║
  ║  The database you provided does not appear       ║
  ║  to match this website.                          ║
  ║                                                  ║
  ║  Website looks like  : {pub_cat.upper():<26}║
  ║  Database looks like : {db_cat.upper():<26}║
  ║                                                  ║
  ║  Please recheck:                                 ║
  ║  → Are you connecting the correct database?      ║
  ║  → Is this the right website URL?                ║
  ║  → Are your credentials for this website?        ║
  ╚══════════════════════════════════════════════════╝
        """)
        return False


def public_mode(url):
    print(Fore.CYAN + "\n  Running Public Mode Analysis...\n")

    results, crawler, crawler_type = smart_crawl(url, max_pages=30)
    crawler.save_results()

    detection = smart_detect(results)
    keywords  = extract_keywords(results, top_n=50)
    analysis  = run_analysis(detection["category"], results, keywords)

    print(Fore.CYAN  + f"\n{'='*60}")
    print(Fore.CYAN  + f"  PUBLIC MODE — Analysis Report")
    print(Fore.CYAN  + f"{'='*60}")
    print(Fore.YELLOW + f"  Category   : {detection['category'].upper()}")
    print(Fore.YELLOW + f"  Confidence : {detection['confidence']}%")
    print(Fore.YELLOW + f"  Range      : {detection['confidence_range']}")
    print(Fore.YELLOW + f"  Uncertainty: {detection['uncertainty']}%")
    print(Fore.YELLOW + f"  Model      : {detection['model_used']}")
    print(Fore.YELLOW + f"  Crawler    : {crawler_type.upper()}")
    print(Fore.YELLOW + f"  Total Pages: {analysis['total_pages']}")

    print(Fore.CYAN + f"\n  Signal Breakdown:")
    breakdown = detection["signal_breakdown"]
    cat = detection["category"]
    print(Fore.WHITE + f"  Keywords   : {breakdown['keyword_scores'].get(cat, 0)}")
    print(Fore.WHITE + f"  URL        : {breakdown['url_scores'].get(cat, 0)}")
    print(Fore.WHITE + f"  Schema     : {breakdown['schema_scores'].get(cat, 0)}")
    print(Fore.WHITE + f"  Price/Date : {breakdown['price_date_scores'].get(cat, 0)}")
    print(Fore.WHITE + f"  Images     : {breakdown['image_scores'].get(cat, 0):.1f}")

    print(Fore.CYAN + f"\n  Image Analysis:")
    img = detection["image_analysis"]
    print(Fore.WHITE + f"  Images Found    : {img['images_found']}")
    print(Fore.WHITE + f"  Images Analyzed : {img['images_analyzed']}")
    print(Fore.WHITE + f"  Image Top Cat   : {img['top_category'].upper()}")
    print(Fore.WHITE + f"  Status          : {img['status']}")

    print(Fore.CYAN + f"\n  Category Probabilities:")
    for c, prob in detection["updated_probs"].items():
        bar = "█" * int(prob * 30)
        print(Fore.YELLOW + f"  {c:<12} {bar:<30} {prob*100:.1f}%")

    print(Fore.CYAN + f"\n  Business Insights:")
    for insight in analysis["insights"]:
        print(Fore.WHITE + f"  {insight}")

    print(Fore.CYAN + f"\n  Top Keywords:")
    for word, count in extract_keywords(results, top_n=10):
        bar = "░" * min(count, 30)
        print(Fore.YELLOW + f"  {word:<20} {bar} ({count})")

    print(Fore.CYAN + f"{'='*60}\n")
    return results, detection, analysis


def owner_mode(url):
    print(Fore.CYAN  + "\n  Running Owner Mode Analysis...\n")
    print(Fore.YELLOW + "  ⚠️  Your credentials are encrypted and never saved.\n")

    from owner.connector import SecureConnector

    max_attempts = 3
    attempt      = 0

    while attempt < max_attempts:
        attempt += 1
        print(Fore.CYAN + f"  Attempt {attempt}/{max_attempts}\n")

        print(Fore.CYAN + "  Select your database type:")
        print("  1. MySQL")
        print("  2. PostgreSQL")
        print("  3. SQLite")
        print("  4. MongoDB")

        db_choice = input("\n  Enter choice (1-4): ").strip()
        db_map    = {"1": "mysql", "2": "postgresql", "3": "sqlite", "4": "mongodb"}
        db_type   = db_map.get(db_choice, "mysql")

        if db_type == "sqlite":
            database = input("  SQLite file path: ").strip()
            host = port = username = password = ""
        else:
            host     = input("  Host (e.g. localhost): ").strip()
            port     = input("  Port: ").strip()
            database = input("  Database name: ").strip()
            username = input("  Username: ").strip()
            password = input("  Password: ").strip()

        connector = SecureConnector()
        connected = connector.connect(db_type, host, port, database, username, password)

        if not connected:
            print(Fore.RED + """
  ╔══════════════════════════════════════════════════╗
  ║           ❌ CONNECTION FAILED                   ║
  ╚══════════════════════════════════════════════════╝
            """)
            if attempt < max_attempts:
                retry = input("  Try again? (y/n): ").strip().lower()
                if retry != "y":
                    print(Fore.RED + "\n  ❌ Owner mode cancelled. No data shared.\n")
                    return None, None, None
            else:
                print(Fore.RED + "\n  ❌ Maximum attempts reached. No data shared.\n")
                return None, None, None
            continue

        db_detection = connector.detect_category_from_db()
        connector.close()

        matched = validate_db_matches_website(url, db_detection)

        if not matched:
            if attempt < max_attempts:
                retry = input("\n  Try with different credentials? (y/n): ").strip().lower()
                if retry != "y":
                    print(Fore.RED + "\n  ❌ Analysis cancelled. No data shared.\n")
                    return None, None, None
            else:
                print(Fore.RED + "\n  ❌ Maximum attempts reached. Analysis cancelled.\n")
                return None, None, None
            continue

        print(Fore.CYAN + "\n  Running full analysis...")
        results, crawler, crawler_type = smart_crawl(url, max_pages=30)
        crawler.save_results()

        keywords = extract_keywords(results, top_n=50)
        analysis = run_analysis(db_detection["category"], results, keywords)

        print(Fore.CYAN  + f"\n{'='*60}")
        print(Fore.CYAN  + f"  OWNER MODE — Full Analysis Report")
        print(Fore.CYAN  + f"{'='*60}")
        print(Fore.YELLOW + f"  Category   : {db_detection['category'].upper()}")
        print(Fore.YELLOW + f"  Confidence : {db_detection['confidence']}%")
        print(Fore.YELLOW + f"  Crawler    : {crawler_type.upper()}")
        print(Fore.CYAN   + f"\n  Tables Found:")
        for table in db_detection["tables"]:
            print(Fore.GREEN + f"  → {table}")

        print(Fore.CYAN + f"\n  Business Insights:")
        for insight in analysis["insights"]:
            print(Fore.WHITE + f"  {insight}")

        print(Fore.CYAN + f"\n  Top Keywords:")
        for word, count in extract_keywords(results, top_n=10):
            bar = "░" * min(count, 30)
            print(Fore.YELLOW + f"  {word:<20} {bar} ({count})")

        print(Fore.CYAN + f"{'='*60}\n")
        return results, db_detection, analysis

    print(Fore.RED + "\n  ❌ Analysis cancelled. No data shared.\n")
    return None, None, None


if __name__ == "__main__":
    print(Fore.CYAN + "\n" + "="*60)
    print(Fore.CYAN + "   🌐 Smart Website Analyzer")
    print(Fore.CYAN + "="*60)

    url = input("\n  Enter website URL: ").strip()

    print(Fore.CYAN + "\n  Select Mode:")
    print("  1. Public Mode  — analyze any website")
    print("  2. Owner Mode   — deep analysis with DB access")

    mode = input("\n  Enter choice (1 or 2): ").strip()

    if mode == "2":
        results, detection, analysis = owner_mode(url)
        if results is None:
            print(Fore.RED + "\n  ⚠️  Owner mode failed.")
            print(Fore.RED + "  ❌ System stopped. No public mode fallback.\n")
    else:
        results, detection, analysis = public_mode(url)
        if results:
            print(Fore.GREEN + "  ✅ Analysis complete!\n")