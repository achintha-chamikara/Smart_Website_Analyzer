import re
from collections import Counter
from urllib.parse import urlparse

# ─── Category keyword lists ───────────────────────────────────────
CATEGORIES = {
    "food": [
        "menu", "food", "restaurant", "dish", "recipe", "cuisine", "chef",
        "meal", "breakfast", "lunch", "dinner", "eat", "drink", "cafe",
        "pizza", "burger", "sushi", "delivery", "order", "taste", "flavor",
        "ingredient", "cooking", "kitchen", "reservation", "catering",
        "takeaway", "buffet", "appetizer", "dessert", "beverage", "spicy",
        "vegetarian", "vegan", "halal", "organic", "fresh", "homemade"
    ],
    "ecommerce": [
        "shop", "store", "buy", "cart", "checkout", "product", "price",
        "shipping", "delivery", "order", "payment", "discount", "sale",
        "offer", "stock", "brand", "review", "rating", "wishlist",
        "purchase", "refund", "return", "category", "filter",
        "in stock", "out of stock", "free shipping", "coupon", "promo",
        "add to cart", "quantity", "sku", "retail", "wholesale"
    ],
    "blog": [
        "blog", "article", "post", "author", "read", "comment", "share",
        "subscribe", "newsletter", "topic", "tag", "news", "latest",
        "trending", "opinion", "guide", "tips", "published", "editor",
        "magazine", "story", "report", "interview", "weekly", "daily",
        "column", "featured", "breaking", "headline", "press", "media"
    ]
}

# ─── URL pattern signals ──────────────────────────────────────────
URL_PATTERNS = {
    "food": [
        r"/menu", r"/food", r"/restaurant", r"/recipe", r"/order",
        r"/delivery", r"/reservation", r"/catering", r"/cuisine"
    ],
    "ecommerce": [
        r"/shop", r"/store", r"/product", r"/cart", r"/checkout",
        r"/category", r"/item", r"/buy", r"/sale", r"/collection"
    ],
    "blog": [
        r"/blog", r"/article", r"/post", r"/news", r"/tag",
        r"/author", r"/category", r"/\d{4}/\d{2}/", r"/archive"
    ]
}

# ─── Schema markup types ──────────────────────────────────────────
SCHEMA_TYPES = {
    "food": [
        "restaurant", "foodestablishment", "bakery", "cafeoricecreamshop",
        "fastfoodrestaurant", "recipe", "foodservice", "bar", "cafe"
    ],
    "ecommerce": [
        "product", "offer", "store", "itemlist", "productgroup",
        "shoppingcart", "onlinestore", "retailer"
    ],
    "blog": [
        "blogposting", "newsarticle", "article", "blog", "website",
        "webpagething", "mediaobject", "journalist", "person"
    ]
}

# ─── Price & date signal patterns ─────────────────────────────────
PRICE_PATTERNS = [
    r"\$\d+", r"£\d+", r"€\d+", r"rs\.\s*\d+", r"lkr\s*\d+",
    r"\d+\.\d{2}", r"price", r"usd", r"free shipping"
]

DATE_PATTERNS = [
    r"\d{4}-\d{2}-\d{2}", r"january|february|march|april|may|june",
    r"july|august|september|october|november|december",
    r"posted on", r"published", r"updated"
]


# ─── Helper: extract all text ─────────────────────────────────────
def extract_all_text(pages_data):
    all_text = ""
    for page in pages_data:
        all_text += " " + page.get("title", "").lower()
        all_text += " " + page.get("meta_description", "").lower()
        all_text += " " + page.get("meta_keywords", "").lower()
        all_text += " " + page.get("full_text", "").lower()
        for tag in ["h1_tags", "h2_tags", "h3_tags"]:
            tags = page.get(tag, [])
            if isinstance(tags, list):
                all_text += " " + " ".join(tags).lower()
    return all_text


# ─── Signal 1: Keyword scoring (30%) ─────────────────────────────
def keyword_score(all_text):
    scores = {}
    for category, keywords in CATEGORIES.items():
        score = sum(all_text.count(kw) for kw in keywords)
        scores[category] = score
    return scores


# ─── Signal 2: URL pattern scoring (20%) ─────────────────────────
def url_pattern_score(pages_data):
    scores = {"food": 0, "ecommerce": 0, "blog": 0}
    all_urls = " ".join(page.get("url", "") for page in pages_data).lower()
    for category, patterns in URL_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, all_urls):
                scores[category] += 10
    return scores


# ─── Signal 3: Schema markup scoring (30%) ───────────────────────
def schema_score(pages_data):
    scores = {"food": 0, "ecommerce": 0, "blog": 0}
    all_text = " ".join(page.get("full_text", "") for page in pages_data).lower()
    for category, types in SCHEMA_TYPES.items():
        for schema_type in types:
            if schema_type in all_text:
                scores[category] += 25
    return scores


# ─── Signal 4: Price & date signals (20%) ────────────────────────
def price_date_score(all_text):
    scores = {"food": 0, "ecommerce": 0, "blog": 0}

    price_hits = sum(1 for p in PRICE_PATTERNS if re.search(p, all_text))
    date_hits = sum(1 for p in DATE_PATTERNS if re.search(p, all_text))

    if price_hits > 0:
        scores["ecommerce"] += price_hits * 8
        scores["food"] += price_hits * 4

    if date_hits > 0:
        scores["blog"] += date_hits * 8

    return scores


# ─── Main detector ────────────────────────────────────────────────
def detect_category(pages_data):
    all_text = extract_all_text(pages_data)

    # Get all signal scores
    kw_scores   = keyword_score(all_text)
    url_scores  = url_pattern_score(pages_data)
    sch_scores  = schema_score(pages_data)
    pd_scores   = price_date_score(all_text)

    # Normalize each signal to 0-100
    def normalize(scores):
        total = sum(scores.values())
        if total == 0:
            return {k: 0 for k in scores}
        return {k: (v / total) * 100 for k, v in scores.items()}

    kw_n  = normalize(kw_scores)
    url_n = normalize(url_scores)
    sch_n = normalize(sch_scores)
    pd_n  = normalize(pd_scores)

    # Weighted final score
    final = {}
    for cat in ["food", "ecommerce", "blog"]:
        final[cat] = round(
            kw_n[cat]  * 0.30 +
            url_n[cat] * 0.20 +
            sch_n[cat] * 0.30 +
            pd_n[cat]  * 0.20,
            2
        )

    detected   = max(final, key=final.get)
    total      = sum(final.values())
    confidence = round((final[detected] / total) * 100, 1) if total > 0 else 0

    return {
        "category"        : detected,
        "confidence"      : confidence,
        "final_scores"    : final,
        "keyword_scores"  : kw_scores,
        "url_scores"      : url_scores,
        "schema_scores"   : sch_scores,
        "price_date_scores": pd_scores,
    }


# ─── Keyword extractor ────────────────────────────────────────────
def extract_keywords(pages_data, top_n=50):
    all_text = extract_all_text(pages_data)
    all_text = re.sub(r"[^a-z\s]", " ", all_text)
    words    = all_text.split()

    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to",
        "for", "of", "with", "by", "from", "is", "are", "was", "were",
        "it", "this", "that", "be", "as", "we", "our", "you", "your",
        "not", "have", "has", "had", "will", "can", "all", "more",
        "their", "they", "its", "about", "up", "out", "if", "into",
        "so", "no", "do", "my", "he", "she", "his", "her", "me", "us",
        "also", "been", "than", "then", "when", "which", "who", "what",
        "how", "where", "would", "could", "should", "may", "might",
        "just", "get", "use", "used", "using", "make", "made", "page",
        "click", "here", "home", "back", "next", "prev", "site", "www",
        "http", "https", "com", "html", "css", "javascript"
    }

    filtered = [w for w in words if w not in stopwords and len(w) > 3]
    return Counter(filtered).most_common(top_n)