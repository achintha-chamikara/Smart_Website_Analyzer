"""
image_analyzer.py
-----------------
Uses OpenAI CLIP to analyze images found on crawled website pages.
Returns category probability scores based on visual content.

How it works:
  1. Collects image URLs from crawled pages
  2. Downloads each image (with timeout + size limits + referer header)
  3. Runs CLIP to compare image against category text prompts
  4. Aggregates scores across all images → final category probabilities
"""

import time
import random
import requests
import torch
from PIL import Image, UnidentifiedImageError
from io import BytesIO
from urllib.parse import urlparse
from transformers import CLIPProcessor, CLIPModel
from colorama import Fore, Style
import warnings

warnings.filterwarnings("ignore")

# ── Reuse user agents from js_crawler (if available) ─────────────────────────
try:
    from crawler.js_crawler import USER_AGENTS
except ImportError:
    # Fallback user agents
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15",
    ]

# ── CLIP model (loaded once, cached locally ~600MB on first run) ──────────────
_model     = None
_processor = None

def _load_clip():
    """Lazy-load CLIP model so it only loads when image analysis is needed."""
    global _model, _processor
    if _model is None:
        print(f"{Fore.CYAN}[IMAGE] Loading CLIP model (first run downloads ~600MB)...{Style.RESET_ALL}")
        _model     = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        _processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        _model.eval()
        print(f"{Fore.GREEN}[IMAGE] CLIP model loaded ✓{Style.RESET_ALL}")
    return _model, _processor


# ── Category prompts fed to CLIP ──────────────────────────────────────────────
# More specific prompts = better CLIP accuracy
CATEGORY_PROMPTS = {
    "food": [
        "a photo of food or a meal",
        "a restaurant menu or dining table",
        "a dish of cooked food",
        "a cafe or coffee shop",
        "pizza, burger, or sushi photo",
        "a chef cooking in a kitchen",
        "desserts, cakes or beverages",
    ],
    "ecommerce": [
        "a product for sale on a website",
        "an online shopping item with price",
        "a product photo on white background",
        "clothing, electronics or gadgets for sale",
        "a shopping cart or checkout page",
        "a retail store product display",
        "packaging or shipping box",
    ],
    "blog": [
        "a blog post article header image",
        "a news article or editorial photo",
        "a person writing or reading",
        "an infographic or data visualization",
        "a journalist or author photo",
        "a website banner for a news site",
        "a magazine layout or editorial design",
    ],
}

# Flatten all prompts into one list, track which category each belongs to
ALL_PROMPTS   = []
PROMPT_CATS   = []
for cat, prompts in CATEGORY_PROMPTS.items():
    for p in prompts:
        ALL_PROMPTS.append(p)
        PROMPT_CATS.append(cat)


# ── Image downloading with Referer header ─────────────────────────────────────
MAX_IMAGES    = 15       # analyse at most 15 images per site (speed vs accuracy)
MAX_IMG_BYTES = 5 * 1024 * 1024  # skip images larger than 5MB
MIN_IMG_SIZE  = 50       # skip tiny icons < 50px on either side

def _collect_image_urls(pages_data):
    """
    Pull all image URLs from crawled pages, deduplicated.
    Prioritizes og:image meta tags as they are most reliable.
    """
    seen  = set()
    og_urls    = []   # og:image first — highest quality, most reliable
    img_urls   = []   # regular img tags second

    for page in pages_data:
        for img in page.get("images", []):
            src    = img.get("src", "")    if isinstance(img, dict) else str(img)
            source = img.get("source", "") if isinstance(img, dict) else ""
            src    = src.strip()
            if src and src not in seen and src.startswith("http"):
                seen.add(src)
                if source == "og_meta":
                    og_urls.append(src)
                else:
                    img_urls.append(src)

    # og:image first, then regular images
    all_urls = og_urls + img_urls
    return all_urls[:MAX_IMAGES * 3]


def _download_image(url, retries=2):
    """
    Download a single image with retry logic and proper Referer header.
    Returns PIL Image or None on failure.
    """
    # Parse the image's own domain to use as Referer
    try:
        parsed = urlparse(url)
        referer = f"{parsed.scheme}://{parsed.netloc}"
    except:
        referer = None

    for attempt in range(retries + 1):
        try:
            # Choose a random user agent
            ua = random.choice(USER_AGENTS)
            headers = {
                "User-Agent": ua,
                "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Connection": "keep-alive",
            }
            if referer:
                headers["Referer"] = referer

            # Optional debug (uncomment to see which URL fails)
            # print(f"[DEBUG] Downloading: {url[:80]}...")

            resp = requests.get(
                url, timeout=8,
                headers=headers,
                verify=False,
                stream=True,
            )
            if resp.status_code != 200:
                continue

            content_length = int(resp.headers.get("Content-Length", 0))
            if content_length > MAX_IMG_BYTES:
                # print(f"[DEBUG] Image too large: {content_length} bytes")
                return None

            raw = BytesIO(resp.content)
            img = Image.open(raw).convert("RGB")

            if img.width < MIN_IMG_SIZE or img.height < MIN_IMG_SIZE:
                return None

            return img

        except Exception as e:
            if attempt < retries:
                time.sleep(0.5)
            else:
                # Only print debug on final failure
                print(f"{Fore.YELLOW}[DEBUG] Failed to download {url[:80]}... Error: {e}{Style.RESET_ALL}")
            continue

    return None


# ── CLIP scoring ──────────────────────────────────────────────────────────────
def _score_image(image, model, processor):
    """
    Run CLIP on one image against all category prompts.
    Returns a dict: {"food": float, "ecommerce": float, "blog": float}
    where values are averaged softmax probabilities for that category's prompts.
    """
    inputs = processor(
        text=ALL_PROMPTS,
        images=image,
        return_tensors="pt",
        padding=True,
        truncation=True,
    )

    with torch.no_grad():
        outputs    = model(**inputs)
        logits     = outputs.logits_per_image   # shape: [1, num_prompts]
        probs      = logits.softmax(dim=-1)[0]  # shape: [num_prompts]

    # Aggregate probabilities by category
    cat_scores = {"food": 0.0, "ecommerce": 0.0, "blog": 0.0}
    cat_counts = {"food": 0,   "ecommerce": 0,   "blog": 0}

    for i, prob in enumerate(probs.tolist()):
        cat = PROMPT_CATS[i]
        cat_scores[cat] += prob
        cat_counts[cat] += 1

    # Average within each category
    for cat in cat_scores:
        if cat_counts[cat] > 0:
            cat_scores[cat] /= cat_counts[cat]

    return cat_scores


# ── Main public function ──────────────────────────────────────────────────────
def analyze_images(pages_data):
    """
    Analyze website images using CLIP.

    Parameters
    ----------
    pages_data : list of dicts
        Output from the crawler — each dict represents one crawled page.

    Returns
    -------
    dict with keys:
        image_scores     : {"food": float, "ecommerce": float, "blog": float}
                           normalized 0–100 scores
        images_analyzed  : int   — how many images were successfully analyzed
        images_found     : int   — how many image URLs were found
        top_category     : str   — category with highest image score
        confidence       : float — top category's score (0–100)
        status           : "ok" | "no_images" | "error"
    """
    empty_result = {
        "image_scores"   : {"food": 0.0, "ecommerce": 0.0, "blog": 0.0},
        "images_analyzed": 0,
        "images_found"   : 0,
        "top_category"   : "unknown",
        "confidence"     : 0.0,
        "status"         : "no_images",
    }

    try:
        image_urls = _collect_image_urls(pages_data)
        empty_result["images_found"] = len(image_urls)

        if not image_urls:
            print(f"{Fore.YELLOW}[IMAGE] No images found on site.{Style.RESET_ALL}")
            return empty_result

        model, processor = _load_clip()

        accumulated = {"food": 0.0, "ecommerce": 0.0, "blog": 0.0}
        analyzed    = 0

        print(f"{Fore.CYAN}[IMAGE] Found {len(image_urls)} images. Analyzing up to {MAX_IMAGES}...{Style.RESET_ALL}")

        for url in image_urls:
            if analyzed >= MAX_IMAGES:
                break

            img = _download_image(url)
            if img is None:
                continue

            scores    = _score_image(img, model, processor)
            for cat in accumulated:
                accumulated[cat] += scores[cat]
            analyzed += 1
            print(f"{Fore.GREEN}  ✓ [{analyzed}/{MAX_IMAGES}] Analyzed: {url[:70]}...{Style.RESET_ALL}")

        if analyzed == 0:
            print(f"{Fore.YELLOW}[IMAGE] Could not download any images.{Style.RESET_ALL}")
            empty_result["status"] = "no_images"
            return empty_result

        # Average scores across all analyzed images
        avg_scores = {cat: round((v / analyzed) * 100, 2) for cat, v in accumulated.items()}

        top_cat    = max(avg_scores, key=avg_scores.get)
        total      = sum(avg_scores.values())
        confidence = round((avg_scores[top_cat] / total) * 100, 1) if total > 0 else 0.0

        print(f"{Fore.MAGENTA}[IMAGE] Results → Food: {avg_scores['food']:.1f} | "
              f"Ecommerce: {avg_scores['ecommerce']:.1f} | "
              f"Blog: {avg_scores['blog']:.1f}{Style.RESET_ALL}")
        print(f"{Fore.MAGENTA}[IMAGE] Top category: {top_cat.upper()} ({confidence:.1f}% confidence){Style.RESET_ALL}")

        return {
            "image_scores"   : avg_scores,
            "images_analyzed": analyzed,
            "images_found"   : len(image_urls),
            "top_category"   : top_cat,
            "confidence"     : confidence,
            "status"         : "ok",
        }

    except Exception as e:
        print(f"{Fore.RED}[IMAGE] Error during image analysis: {e}{Style.RESET_ALL}")
        empty_result["status"] = "error"
        return empty_result