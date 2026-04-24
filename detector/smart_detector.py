"""
smart_detector.py
-----------------
The upgraded detector that combines ALL signals:
    1. Original signals  (keyword, url, schema, price/date)  ← from detector.py
    2. Image signal      (CLIP visual analysis)              ← from image_analyzer.py
    3. ML scoring        (Logistic Regression + Bayesian)    ← from ml_scorer.py

This is the NEW entry point — call smart_detect() instead of detect_category().
The old detect_category() still works and is used internally here.

Output example:
{
    "category"        : "ecommerce",
    "confidence"      : 87.3,
    "confidence_range": "81.2% – 92.8%",   ← Bayesian credible interval
    "uncertainty"     : 12.7,
    "model_used"      : "logistic_regression",

    "signal_breakdown": {
        "keyword_scores"    : {"food": 12, "ecommerce": 87, "blog": 3},
        "url_scores"        : {"food": 0,  "ecommerce": 30, "blog": 0},
        "schema_scores"     : {"food": 0,  "ecommerce": 75, "blog": 0},
        "price_date_scores" : {"food": 4,  "ecommerce": 48, "blog": 8},
        "image_scores"      : {"food": 12.3, "ecommerce": 61.2, "blog": 26.5},
    },

    "image_analysis": {
        "images_analyzed": 10,
        "images_found"   : 24,
        "top_category"   : "ecommerce",
        "status"         : "ok",
    },

    "raw_probs"      : {"food": 0.05, "ecommerce": 0.88, "blog": 0.07},
    "updated_probs"  : {"food": 0.06, "ecommerce": 0.87, "blog": 0.07},
}
"""

from colorama import Fore, Style

# Import original detector signals
from detector.detector import (
    detect_category,
    extract_keywords,
)

# Import new modules
from detector.image_analyzer import analyze_images
from detector.ml_scorer       import ml_score

CATEGORY_EMOJI = {
    "food"      : "🍕",
    "ecommerce" : "🛒",
    "blog"      : "📰",
    "unknown"   : "❓",
}


def smart_detect(pages_data, analyze_images_flag=True, verbose=True):
    """
    Full smart detection pipeline.

    Parameters
    ----------
    pages_data          : list of dicts from crawler
    analyze_images_flag : set False to skip image analysis (faster)
    verbose             : print progress to terminal

    Returns
    -------
    Full result dict (see module docstring for example)
    """

    if verbose:
        print(f"\n{Fore.CYAN}{'='*55}")
        print(f"  🧠 SMART DETECTOR — Starting Analysis")
        print(f"{'='*55}{Style.RESET_ALL}\n")

    # ── Step 1: Run original signal detection ─────────────────────────────────
    if verbose:
        print(f"{Fore.CYAN}[STEP 1] Running original signals (keyword/url/schema/price)...{Style.RESET_ALL}")

    base_result = detect_category(pages_data)

    keyword_scores     = base_result["keyword_scores"]
    url_scores         = base_result["url_scores"]
    schema_scores      = base_result["schema_scores"]
    price_date_scores  = base_result["price_date_scores"]

    if verbose:
        print(f"{Fore.GREEN}  ✓ Base detection: {base_result['category'].upper()} "
              f"({base_result['confidence']}% base confidence){Style.RESET_ALL}")

    # ── Step 2: Image analysis via CLIP ───────────────────────────────────────
    image_result = {"image_scores": {"food": 0.0, "ecommerce": 0.0, "blog": 0.0},
                    "images_analyzed": 0, "images_found": 0,
                    "top_category": "unknown", "status": "skipped"}

    if analyze_images_flag:
        if verbose:
            print(f"\n{Fore.CYAN}[STEP 2] Running CLIP image analysis...{Style.RESET_ALL}")
        image_result = analyze_images(pages_data)
    else:
        if verbose:
            print(f"{Fore.YELLOW}[STEP 2] Image analysis skipped (analyze_images_flag=False){Style.RESET_ALL}")

    image_scores = image_result.get("image_scores", {"food": 0.0, "ecommerce": 0.0, "blog": 0.0})

    # ── Step 3: ML scoring with all 5 signals ─────────────────────────────────
    if verbose:
        print(f"\n{Fore.CYAN}[STEP 3] Running ML scorer (Logistic Regression + Bayesian)...{Style.RESET_ALL}")

    ml_result = ml_score(
        keyword_scores,
        url_scores,
        schema_scores,
        price_date_scores,
        image_scores,
    )

    bayes      = ml_result["bayesian"]
    category   = bayes["top_category"]
    confidence = bayes["confidence"]
    emoji      = CATEGORY_EMOJI.get(category, "❓")

    # ── Step 4: Extract top keywords for context ───────────────────────────────
    top_keywords = [word for word, _ in extract_keywords(pages_data, top_n=10)]

    # ── Step 5: Assemble final result ─────────────────────────────────────────
    result = {
        # Primary output
        "category"         : category,
        "confidence"       : confidence,
        "confidence_range" : f"{bayes['interval_low']}% – {bayes['interval_high']}%",
        "uncertainty"      : bayes["uncertainty"],
        "model_used"       : ml_result["model_used"],

        # Probability breakdown
        "raw_probs"        : ml_result["raw_probs"],
        "updated_probs"    : bayes["updated_probs"],

        # Signal breakdown (for dashboard / transparency)
        "signal_breakdown" : {
            "keyword_scores"    : keyword_scores,
            "url_scores"        : url_scores,
            "schema_scores"     : schema_scores,
            "price_date_scores" : price_date_scores,
            "image_scores"      : image_scores,
        },

        # Image analysis metadata
        "image_analysis"   : {
            "images_analyzed": image_result.get("images_analyzed", 0),
            "images_found"   : image_result.get("images_found", 0),
            "top_category"   : image_result.get("top_category", "unknown"),
            "status"         : image_result.get("status", "skipped"),
        },

        # Feature vector (useful for debugging / training data collection)
        "feature_vector"   : ml_result["feature_vector"],

        # Base detector result (for comparison)
        "base_detection"   : {
            "category"  : base_result["category"],
            "confidence": base_result["confidence"],
        },

        # Top keywords found
        "top_keywords"     : top_keywords,
    }

    # ── Final summary print ───────────────────────────────────────────────────
    if verbose:
        print(f"\n{Fore.MAGENTA}{'='*55}")
        print(f"  {emoji} RESULT: {category.upper()}")
        print(f"  Confidence     : {confidence}%")
        print(f"  Credible range : {result['confidence_range']}")
        print(f"  Uncertainty    : {bayes['uncertainty']}%")
        print(f"  Model used     : {ml_result['model_used']}")
        print(f"  Images analyzed: {result['image_analysis']['images_analyzed']}")
        print(f"\n  Probabilities:")
        for cat, prob in bayes["updated_probs"].items():
            bar = "█" * int(prob * 30)
            print(f"    {CATEGORY_EMOJI.get(cat,''):<2} {cat:<12} {bar:<30} {prob*100:.1f}%")
        print(f"{'='*55}{Style.RESET_ALL}\n")

    return result


def collect_training_example(pages_data, true_label, save_path="detector/training_data.jsonl"):
    """
    Helper to collect labeled training examples.
    Run this on websites you know the category of — builds your training dataset.

    Parameters
    ----------
    pages_data : list of dicts from crawler
    true_label : "food" | "ecommerce" | "blog"
    save_path  : path to append JSONL training data
    """
    import json, os

    base_result  = detect_category(pages_data)
    image_result = analyze_images(pages_data)

    example = {
        "label"             : true_label,
        "keyword_scores"    : base_result["keyword_scores"],
        "url_scores"        : base_result["url_scores"],
        "schema_scores"     : base_result["schema_scores"],
        "price_date_scores" : base_result["price_date_scores"],
        "image_scores"      : image_result.get("image_scores", {"food": 0, "ecommerce": 0, "blog": 0}),
        "url_hint"          : pages_data[0].get("url", "") if pages_data else "",
    }

    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    with open(save_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(example) + "\n")

    print(f"{Fore.GREEN}[TRAIN] Saved example: label={true_label} → {save_path}{Style.RESET_ALL}")
    return example


def train_from_file(training_data_path="detector/training_data.jsonl"):
    """
    Load saved training examples and train the LR model.

    Usage:
        from detector.smart_detector import train_from_file
        train_from_file()
    """
    import json
    from detector.ml_scorer import train_model

    if not __import__("os").path.exists(training_data_path):
        print(f"{Fore.RED}[TRAIN] Training data file not found: {training_data_path}{Style.RESET_ALL}")
        print(f"{Fore.YELLOW}[TRAIN] Use collect_training_example() to build training data first.{Style.RESET_ALL}")
        return None

    examples = []
    with open(training_data_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                examples.append(json.loads(line))

    print(f"{Fore.CYAN}[TRAIN] Loaded {len(examples)} training examples.{Style.RESET_ALL}")
    accuracy = train_model(examples)
    return accuracy