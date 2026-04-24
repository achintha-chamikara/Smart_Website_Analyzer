"""
ml_scorer.py
------------
Logistic Regression model that learns optimal signal weights
instead of using hardcoded percentages.

Two modes:
  1. UNTRAINED  — falls back to weighted average (same as old detector)
  2. TRAINED    — uses fitted LogisticRegression for better accuracy

Training data is built from labeled examples in:
    detector/training_data.py   (you add labeled websites here)

The trained model is saved to:
    detector/models/lr_model.pkl

Bayesian confidence update
--------------------------
After LR gives probabilities, we apply a Dirichlet-based Bayesian
update. This gives a confidence *interval* rather than just a point
estimate — more statistically honest and impressive for a Stats project!
"""

import os
import json
import numpy as np
import joblib
from colorama import Fore, Style

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR  = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "lr_model.pkl")

CATEGORIES = ["food", "ecommerce", "blog"]

# ── Fallback weights (used when model not yet trained) ────────────────────────
# Upgraded from original: image signal added as 5th feature
FALLBACK_WEIGHTS = {
    "keyword" : 0.25,
    "url"     : 0.15,
    "schema"  : 0.25,
    "price"   : 0.15,
    "image"   : 0.20,   # new signal
}


# ── Feature engineering ───────────────────────────────────────────────────────
def build_feature_vector(keyword_scores, url_scores, schema_scores,
                          price_date_scores, image_scores):
    """
    Convert raw signal scores into a flat feature vector for the ML model.

    Feature vector layout (15 features):
        [kw_food, kw_ecom, kw_blog,
         url_food, url_ecom, url_blog,
         sch_food, sch_ecom, sch_blog,
         pd_food,  pd_ecom,  pd_blog,
         img_food, img_ecom, img_blog]

    Each group is normalized to sum to 1 (relative signal strength).
    """
    def safe_normalize(d):
        vals  = np.array([d.get(c, 0.0) for c in CATEGORIES], dtype=float)
        total = vals.sum()
        return vals / total if total > 0 else vals

    kw  = safe_normalize(keyword_scores)
    url = safe_normalize(url_scores)
    sch = safe_normalize(schema_scores)
    pd  = safe_normalize(price_date_scores)
    img = safe_normalize(image_scores)

    return np.concatenate([kw, url, sch, pd, img])   # shape: (15,)


# ── Bayesian confidence update ────────────────────────────────────────────────
def bayesian_update(raw_probs, prior_strength=2.0):
    """
    Apply a Dirichlet-based Bayesian update to raw probabilities.

    Why: Raw LR probabilities can be overconfident. The Dirichlet prior
    pulls extreme predictions slightly toward 1/3 (uniform), giving more
    honest confidence estimates.

    Parameters
    ----------
    raw_probs     : dict {"food": p1, "ecommerce": p2, "blog": p3}
    prior_strength: how strong the uniform prior is (higher = more conservative)

    Returns
    -------
    dict with:
        updated_probs  : Bayesian-updated probabilities
        confidence     : top category probability * 100
        uncertainty    : 1 - confidence (how unsure we are)
        interval_low   : lower bound of 90% credible interval for top cat
        interval_high  : upper bound of 90% credible interval for top cat
    """
    probs = np.array([raw_probs.get(c, 0.0) for c in CATEGORIES])
    probs = np.clip(probs, 1e-9, 1.0)
    probs /= probs.sum()

    # Dirichlet concentration parameters
    # α = prior_strength * (1/3) + observed evidence
    alpha = prior_strength * (1.0 / len(CATEGORIES)) + probs * 10.0

    # Posterior mean
    posterior = alpha / alpha.sum()

    # 90% credible interval for the top category using Beta approximation
    top_idx   = int(np.argmax(posterior))
    alpha_top = alpha[top_idx]
    beta_top  = alpha.sum() - alpha_top

    # Beta distribution 5th and 95th percentiles
    from scipy.stats import beta as beta_dist
    low  = round(float(beta_dist.ppf(0.05, alpha_top, beta_top)) * 100, 1)
    high = round(float(beta_dist.ppf(0.95, alpha_top, beta_top)) * 100, 1)

    updated = {CATEGORIES[i]: round(float(posterior[i]), 4) for i in range(len(CATEGORIES))}
    top_cat = CATEGORIES[top_idx]

    return {
        "updated_probs" : updated,
        "top_category"  : top_cat,
        "confidence"    : round(float(posterior[top_idx]) * 100, 1),
        "uncertainty"   : round((1 - float(posterior[top_idx])) * 100, 1),
        "interval_low"  : low,
        "interval_high" : high,
    }


# ── Fallback scoring (no trained model) ──────────────────────────────────────
def _fallback_score(feature_vector):
    """
    Weighted average fallback when LR model is not trained yet.
    Uses FALLBACK_WEIGHTS — still better than old detector because
    it includes the image signal.
    """
    # feature_vector is [kw*3, url*3, sch*3, pd*3, img*3]
    kw  = feature_vector[0:3]
    url = feature_vector[3:6]
    sch = feature_vector[6:9]
    pd  = feature_vector[9:12]
    img = feature_vector[12:15]

    w = FALLBACK_WEIGHTS
    combined = (
        kw  * w["keyword"] +
        url * w["url"]     +
        sch * w["schema"]  +
        pd  * w["price"]   +
        img * w["image"]
    )

    total = combined.sum()
    if total > 0:
        combined /= total

    return {CATEGORIES[i]: round(float(combined[i]), 4) for i in range(len(CATEGORIES))}


# ── Model training ────────────────────────────────────────────────────────────
def train_model(training_examples):
    """
    Train and save the logistic regression model.

    Parameters
    ----------
    training_examples : list of dicts, each with keys:
        keyword_scores, url_scores, schema_scores,
        price_date_scores, image_scores, label  (food/ecommerce/blog)

    Returns
    -------
    accuracy : float (cross-validated)
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_score
    from sklearn.preprocessing import LabelEncoder

    if len(training_examples) < 10:
        print(f"{Fore.YELLOW}[ML] Need at least 10 labeled examples to train. "
              f"Currently have {len(training_examples)}.{Style.RESET_ALL}")
        return None

    X, y = [], []
    for ex in training_examples:
        fv = build_feature_vector(
            ex["keyword_scores"],
            ex["url_scores"],
            ex["schema_scores"],
            ex["price_date_scores"],
            ex.get("image_scores", {"food": 0, "ecommerce": 0, "blog": 0}),
        )
        X.append(fv)
        y.append(ex["label"])

    X = np.array(X)
    le = LabelEncoder()
    y_enc = le.fit_transform(y)

    model = LogisticRegression(
        multi_class="multinomial",
        solver="lbfgs",
        max_iter=1000,
        C=1.0,
        random_state=42,
    )

    # Cross-validated accuracy
    cv_scores = cross_val_score(model, X, y_enc, cv=min(5, len(training_examples) // 2))
    accuracy  = round(float(cv_scores.mean()) * 100, 1)

    # Fit on all data
    model.fit(X, y_enc)

    # Save model + label encoder
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump({"model": model, "label_encoder": le}, MODEL_PATH)

    print(f"{Fore.GREEN}[ML] Model trained! CV Accuracy: {accuracy}% | "
          f"Saved to {MODEL_PATH}{Style.RESET_ALL}")
    return accuracy


def load_model():
    """Load trained model from disk. Returns None if not trained yet."""
    if not os.path.exists(MODEL_PATH):
        return None, None
    try:
        saved = joblib.load(MODEL_PATH)
        return saved["model"], saved["label_encoder"]
    except Exception as e:
        print(f"{Fore.YELLOW}[ML] Could not load model: {e}{Style.RESET_ALL}")
        return None, None


# ── Main scoring function ─────────────────────────────────────────────────────
def ml_score(keyword_scores, url_scores, schema_scores,
             price_date_scores, image_scores):
    """
    Main function called by smart_detector.py.

    Returns
    -------
    dict with:
        raw_probs      : {"food": p, "ecommerce": p, "blog": p}
        bayesian       : full Bayesian result dict
        model_used     : "logistic_regression" | "weighted_fallback"
        feature_vector : the 15-dim feature vector (for transparency)
    """
    fv           = build_feature_vector(keyword_scores, url_scores,
                                        schema_scores, price_date_scores,
                                        image_scores)
    model, le    = load_model()

    if model is not None:
        # ── Trained LR model ──────────────────────────────────────────────────
        proba        = model.predict_proba(fv.reshape(1, -1))[0]
        class_order  = list(le.classes_)                     # e.g. ["blog","ecommerce","food"]
        raw_probs    = {
            CATEGORIES[i]: round(float(proba[class_order.index(CATEGORIES[i])]), 4)
            for i in range(len(CATEGORIES))
        }
        model_used   = "logistic_regression"
        print(f"{Fore.GREEN}[ML] Using trained Logistic Regression model ✓{Style.RESET_ALL}")
    else:
        # ── Fallback weighted average ─────────────────────────────────────────
        raw_probs  = _fallback_score(fv)
        model_used = "weighted_fallback"
        print(f"{Fore.YELLOW}[ML] No trained model found — using weighted fallback. "
              f"Run train_model() to improve accuracy.{Style.RESET_ALL}")

    bayes_result = bayesian_update(raw_probs)

    return {
        "raw_probs"     : raw_probs,
        "bayesian"      : bayes_result,
        "model_used"    : model_used,
        "feature_vector": fv.tolist(),
    }