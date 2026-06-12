import json
import os
import difflib
from typing import List, Dict, Any

CATALOG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "catalog.json")

def load_catalog() -> Dict[str, Any]:
    """Helper to load the product catalog JSON file."""
    try:
        with open(CATALOG_PATH, "r") as f:
            return json.load(f)
    except Exception as e:
        return {"plans": []}

def search_catalog(query: str) -> str:
    """
    Search the company product catalog for information on plans, pricing, and features.
    Always invoke this tool when the user asks about product pricing, features, or plans.

    Args:
        query: The search term or query (e.g. "enterprise pricing", "starter features", "does it have SSO").
    """
    catalog = load_catalog()
    plans = catalog.get("plans", [])
    if not plans:
        return "The product catalog is currently empty."

    query_lower = query.lower()
    scores = []

    for plan in plans:
        score = 0
        name_lower = plan["name"].lower()
        desc_lower = plan.get("description", "").lower()

        if name_lower in query_lower:
            score += 10

        for word in query_lower.split():
            if len(word) > 2:
                if word in name_lower:
                    score += 2
                if word in desc_lower:
                    score += 1
                
                for feature in plan.get("features", []):
                    feature_lower = feature.lower()
                    if word in feature_lower:
                        score += 2
                    ratio = difflib.SequenceMatcher(None, word, feature_lower).ratio()
                    if ratio > 0.7:
                        score += 3

        scores.append((plan, score))

    scores.sort(key=lambda x: x[1], reverse=True)

    general_keywords = ["price", "pricing", "cost", "how much", "plans", "options", "packages", "catalog"]
    is_general = any(kw in query_lower for kw in general_keywords)
    top_score = scores[0][1]

    if top_score == 0 or is_general:
        results = []
        for plan in plans:
            results.append(
                f"Plan: {plan['name']}\n"
                f"Price: {plan['price']}\n"
                f"Description: {plan.get('description', 'N/A')}\n"
                f"Features: {', '.join(plan['features'])}\n"
            )
        return "Here is the full product catalog:\n\n" + "\n---\n\n".join(results)

    top_plans = [item for item in scores if item[1] == top_score or (top_score > 0 and item[1] >= top_score * 0.7)]
    results = []
    for plan, score in top_plans:
        results.append(
            f"Plan: {plan['name']}\n"
            f"Price: {plan['price']}\n"
            f"Description: {plan.get('description', 'N/A')}\n"
            f"Features: {', '.join(plan['features'])}\n"
        )
    return "Here are the catalog results matching your query:\n\n" + "\n---\n\n".join(results)
