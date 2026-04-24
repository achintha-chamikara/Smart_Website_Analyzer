import re

def analyze_food(pages_data, keywords):
    keyword_dict = dict(keywords)

    food_items = [
        "pizza", "burger", "sushi", "chicken", "pasta", "salad", "soup",
        "dessert", "coffee", "tea", "rice", "noodles", "sandwich", "steak",
        "seafood", "vegetarian", "vegan", "spicy", "grilled", "fried",
        "bakery", "cake", "bread", "juice", "smoothie", "wrap", "taco"
    ]
    service_items = [
        "delivery", "takeaway", "dine", "reservation", "catering",
        "order", "pickup", "drive", "buffet", "table"
    ]

    found_food     = {k: v for k, v in keyword_dict.items() if k in food_items}
    found_services = {k: v for k, v in keyword_dict.items() if k in service_items}
    top_food       = sorted(found_food.items(),     key=lambda x: x[1], reverse=True)[:10]
    top_services   = sorted(found_services.items(), key=lambda x: x[1], reverse=True)

    all_text = " ".join(p.get("full_text", "") for p in pages_data).lower()
    all_urls = " ".join(p.get("url", "")       for p in pages_data).lower()
    prices   = list(set(re.findall(
        r"(?:rs\.?|lkr|usd|\$|£|€)\s*[\d,]+(?:\.\d+)?", all_text
    )))[:10]

    has_delivery    = "delivery" in keyword_dict or "delivery" in all_urls or "takeaway" in all_urls
    has_reservation = "reservation" in keyword_dict or "reservation" in all_urls or "booking" in all_urls
    has_menu        = "menu" in keyword_dict or "/menu" in all_urls
    has_reviews     = "review" in keyword_dict or "rating" in keyword_dict or "review" in all_urls

    insights = []
    insights.append("✅ Delivery service detected" if has_delivery
                    else "⚠️ No delivery keywords — consider adding delivery service")
    insights.append("✅ Reservation system detected" if has_reservation
                    else "⚠️ No reservation system — consider adding table booking")
    insights.append("✅ Menu page detected" if has_menu
                    else "⚠️ No clear menu page — add a dedicated menu page")
    insights.append("✅ Customer reviews detected" if has_reviews
                    else "⚠️ No reviews section — consider adding customer reviews")
    insights.append(f"✅ {len(prices)} price mentions found" if prices
                    else "⚠️ No prices visible — consider showing prices clearly")

    return {
        "category"          : "Food & Restaurant",
        "top_food_keywords" : top_food,
        "top_services"      : top_services,
        "prices_found"      : prices,
        "total_pages"       : len(pages_data),
        "insights"          : insights
    }


def analyze_ecommerce(pages_data, keywords):
    keyword_dict = dict(keywords)

    product_terms = [
        "product", "item", "collection", "brand", "model", "size",
        "color", "stock", "quantity", "sku", "category", "filter",
        "search", "sort", "compare", "wishlist", "featured"
    ]
    sales_terms = [
        "sale", "discount", "offer", "promo", "coupon", "deal",
        "clearance", "bundle", "free", "gift", "reward", "points",
        "flash", "voucher", "savings", "percent", "limited"
    ]
    trust_terms = [
        "review", "rating", "testimonial", "guarantee", "warranty",
        "refund", "return", "secure", "verified", "certified"
    ]

    found_products = {k: v for k, v in keyword_dict.items() if k in product_terms}
    found_sales    = {k: v for k, v in keyword_dict.items() if k in sales_terms}
    found_trust    = {k: v for k, v in keyword_dict.items() if k in trust_terms}

    top_products = sorted(found_products.items(), key=lambda x: x[1], reverse=True)[:10]
    top_sales    = sorted(found_sales.items(),    key=lambda x: x[1], reverse=True)[:5]
    top_trust    = sorted(found_trust.items(),    key=lambda x: x[1], reverse=True)[:5]

    all_text = " ".join(p.get("full_text", "") for p in pages_data).lower()
    all_urls = " ".join(p.get("url", "")       for p in pages_data).lower()
    prices   = list(set(re.findall(
        r"(?:rs\.?|lkr|usd|\$|£|€)\s*[\d,]+(?:\.\d+)?", all_text
    )))[:10]

    has_cart     = "cart" in keyword_dict or "checkout" in keyword_dict or "/cart" in all_urls or "/checkout" in all_urls
    has_promo    = bool(found_sales) or "sale" in all_urls or "discount" in all_urls or "voucher" in all_urls or "flash" in all_urls
    has_trust    = bool(found_trust)
    has_shipping = "shipping" in keyword_dict or "delivery" in keyword_dict or "shipping" in all_urls
    has_search   = "search" in keyword_dict or "/search" in all_urls or "search" in all_urls

    insights = []
    insights.append("✅ Shopping cart detected" if has_cart
                    else "⚠️ No cart/checkout — check ecommerce setup")
    insights.append("✅ Promotions detected" if has_promo
                    else "⚠️ No promotions — consider adding discount offers")
    insights.append("✅ Trust signals detected — good for conversions" if has_trust
                    else "⚠️ No trust signals — add reviews, guarantees, secure badges")
    insights.append("✅ Shipping information found" if has_shipping
                    else "⚠️ No shipping info — add clear shipping details")
    insights.append("✅ Search functionality detected" if has_search
                    else "⚠️ No search feature — important for ecommerce")
    insights.append(f"✅ {len(prices)} product prices found" if prices
                    else "⚠️ No prices visible — check product listings")

    return {
        "category"             : "E-commerce",
        "top_product_keywords" : top_products,
        "top_sales_keywords"   : top_sales,
        "top_trust_keywords"   : top_trust,
        "prices_found"         : prices,
        "total_pages"          : len(pages_data),
        "insights"             : insights
    }


def analyze_blog(pages_data, keywords):
    keyword_dict = dict(keywords)

    content_terms = [
        "article", "post", "story", "report", "guide", "tutorial",
        "review", "opinion", "interview", "feature", "column", "series"
    ]
    engagement_terms = [
        "comment", "share", "like", "subscribe", "follow", "newsletter",
        "social", "facebook", "twitter", "instagram", "youtube", "rss"
    ]
    topic_terms = [
        "news", "politics", "technology", "science", "health", "sports",
        "business", "entertainment", "travel", "food", "fashion", "education"
    ]

    found_content    = {k: v for k, v in keyword_dict.items() if k in content_terms}
    found_engagement = {k: v for k, v in keyword_dict.items() if k in engagement_terms}
    found_topics     = {k: v for k, v in keyword_dict.items() if k in topic_terms}

    top_content    = sorted(found_content.items(),    key=lambda x: x[1], reverse=True)[:10]
    top_engagement = sorted(found_engagement.items(), key=lambda x: x[1], reverse=True)[:5]
    top_topics     = sorted(found_topics.items(),     key=lambda x: x[1], reverse=True)[:5]

    all_urls = " ".join(p.get("url", "") for p in pages_data).lower()

    total_articles = sum(
        1 for p in pages_data
        if any(term in p.get("url", "").lower()
               for term in ["/post", "/article", "/blog", "/news", "/story"])
    )

    has_newsletter = "subscribe" in keyword_dict or "newsletter" in keyword_dict or "subscribe" in all_urls
    has_comments   = "comment" in keyword_dict or "comment" in all_urls
    has_social     = bool(found_engagement)
    has_topics     = bool(found_topics)

    insights = []
    insights.append("✅ Newsletter detected — good for retention" if has_newsletter
                    else "⚠️ No newsletter — add email subscription for readers")
    insights.append("✅ Comment section detected" if has_comments
                    else "⚠️ No comments — consider adding for engagement")
    insights.append(f"✅ Social features: {', '.join(list(found_engagement.keys())[:3])}" if has_social
                    else "⚠️ No social sharing — add share buttons to posts")
    insights.append(f"✅ Main topics: {', '.join(list(found_topics.keys())[:3])}" if has_topics
                    else "⚠️ No clear topics detected")
    insights.append(f"✅ {total_articles} article pages detected" if total_articles > 0
                    else "⚠️ Article pages not clearly structured in URLs")

    return {
        "category"                : "Blog / News",
        "top_content_keywords"    : top_content,
        "top_engagement_keywords" : top_engagement,
        "top_topics"              : top_topics,
        "total_articles"          : total_articles,
        "total_pages"             : len(pages_data),
        "insights"                : insights
    }


def run_analysis(category, pages_data, keywords):
    if category == "food":
        return analyze_food(pages_data, keywords)
    elif category == "ecommerce":
        return analyze_ecommerce(pages_data, keywords)
    elif category == "blog":
        return analyze_blog(pages_data, keywords)
    else:
        return {
            "category"   : "Unknown",
            "insights"   : ["Could not determine website category"],
            "total_pages": len(pages_data)
        }