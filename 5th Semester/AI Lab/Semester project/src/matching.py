"""Match lost reports against found reports.

Two permitted algorithms work together here:

* the CNN (``cnn.py``) turns every item photograph into a 128-d embedding
  and predicts its category;
* K-Nearest Neighbours over those embeddings (cosine distance) retrieves
  the visually closest reports of the opposite type.

The image score is then combined with transparent, explainable context
signals - category agreement, same location and date closeness - so a
match can always be justified to the user instead of being a black box.
"""
from __future__ import annotations

from datetime import date

import numpy as np
from sklearn.neighbors import NearestNeighbors

WEIGHTS = {"image": 0.65, "category": 0.20, "location": 0.10, "date": 0.05}


def knn_candidates(query_embedding: np.ndarray, embeddings: np.ndarray,
                   k: int = 10) -> list[tuple[int, float]]:
    """Return [(index, cosine_similarity)] for the k nearest embeddings."""
    if len(embeddings) == 0:
        return []
    k = min(k, len(embeddings))
    knn = NearestNeighbors(n_neighbors=k, metric="cosine").fit(embeddings)
    distances, indices = knn.kneighbors(query_embedding.reshape(1, -1))
    return [(int(i), float(1.0 - d)) for i, d in zip(indices[0], distances[0])]


def _date_score(a: str, b: str) -> float:
    try:
        da, db = date.fromisoformat(a), date.fromisoformat(b)
    except (ValueError, TypeError):
        return 0.5
    days = abs((da - db).days)
    return max(0.0, 1.0 - days / 30.0)  # full credit same day, zero after a month


def combined_score(image_similarity: float, query: dict, candidate: dict) -> dict:
    """Explainable match score between a report and a candidate report."""
    image = max(0.0, min(1.0, (image_similarity + 1.0) / 2.0)) \
        if image_similarity < 0 else max(0.0, min(1.0, image_similarity))
    category = 1.0 if query.get("category") == candidate.get("category") else 0.0
    location = 1.0 if (query.get("location") or "").strip().lower() == \
        (candidate.get("location") or "").strip().lower() and query.get("location") else 0.0
    date_s = _date_score(query.get("item_date", ""), candidate.get("item_date", ""))
    total = (WEIGHTS["image"] * image + WEIGHTS["category"] * category
             + WEIGHTS["location"] * location + WEIGHTS["date"] * date_s)
    return {
        "total": round(float(total), 4),
        "image": round(float(image), 4),
        "category": category,
        "location": location,
        "date": round(float(date_s), 4),
    }


def match_band(score: float) -> str:
    if score >= 0.75:
        return "High"
    if score >= 0.55:
        return "Medium"
    return "Low"


def rank_matches(query: dict, query_embedding: np.ndarray,
                 candidates: list[dict], candidate_embeddings: np.ndarray,
                 top_n: int = 5) -> list[dict]:
    """Rank candidate reports for one query report, best first."""
    results = []
    for idx, similarity in knn_candidates(query_embedding, candidate_embeddings,
                                          k=max(top_n * 3, top_n)):
        candidate = candidates[idx]
        score = combined_score(similarity, query, candidate)
        results.append({**candidate, "score": score, "band": match_band(score["total"])})
    results.sort(key=lambda r: r["score"]["total"], reverse=True)
    return results[:top_n]
