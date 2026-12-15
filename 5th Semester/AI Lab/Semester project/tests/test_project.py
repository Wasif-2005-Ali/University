"""Unit tests: CNN gradients/shapes, matching score, database claim flow."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cnn import LostFoundCNN  # noqa: E402
import db as dbmod  # noqa: E402
from matching import combined_score, knn_candidates, match_band  # noqa: E402


def test_cnn_shapes_and_probabilities():
    model = LostFoundCNN(seed=1)
    x = np.random.default_rng(0).standard_normal((3, 80, 80, 3)).astype(np.float32)
    proba = model.predict_proba(x)
    assert proba.shape == (3, 10)
    assert np.allclose(proba.sum(axis=1), 1.0, atol=1e-5)
    emb = model.embed(x)
    assert emb.shape == (3, 128)
    assert np.allclose(np.linalg.norm(emb, axis=1), 1.0, atol=1e-5)


def test_cnn_gradient_matches_numerical():
    rng = np.random.default_rng(0)
    model = LostFoundCNN(seed=1)
    model.dropout_p = 0.0
    x = (rng.standard_normal((4, 32, 32, 3)) * 0.5).astype(np.float32)
    y = np.array([0, 3, 5, 9])
    layer, idx = model.conv2, (50, 10)
    original = float(layer.W[idx])
    eps = 1e-3
    layer.W[idx] = original + eps
    loss_plus, _ = model.loss_and_grads(x, y, label_smoothing=0.0)
    layer.W[idx] = original - eps
    loss_minus, _ = model.loss_and_grads(x, y, label_smoothing=0.0)
    layer.W[idx] = original
    model.loss_and_grads(x, y, label_smoothing=0.0)
    numerical = (loss_plus - loss_minus) / (2 * eps)
    assert abs(float(layer.dW[idx]) - numerical) < 1e-3


def test_knn_returns_closest_first():
    embeddings = np.eye(4, 128, dtype=np.float32)
    query = embeddings[2].copy()
    result = knn_candidates(query, embeddings, k=2)
    assert result[0][0] == 2
    assert result[0][1] > 0.99


def test_combined_score_is_explainable_and_bounded():
    query = {"category": "wallet", "location": "Main Library",
             "item_date": "2026-12-10"}
    same = {"category": "wallet", "location": "Main Library",
            "item_date": "2026-12-10"}
    different = {"category": "book", "location": "Cafeteria",
                 "item_date": "2026-10-01"}
    high = combined_score(0.95, query, same)
    low = combined_score(0.20, query, different)
    assert 0 <= low["total"] < high["total"] <= 1
    assert match_band(high["total"]) == "High"


def test_claim_requires_correct_answer(tmp_path):
    conn = dbmod.connect(tmp_path / "test.db")
    item_id = dbmod.add_item(conn, {
        "report_type": "found", "title": "Black wallet", "category": "wallet",
        "location": "Main Library", "item_date": "2026-12-10",
        "contact_name": "Office", "contact_info": "office@example.edu",
        "verification_question": "What colour is the stitching?",
        "verification_answer": "Red",
    }, embedding=np.zeros(128, dtype=np.float32))
    assert dbmod.verify_claim(conn, item_id, "blue") is False
    assert dbmod.verify_claim(conn, item_id, " red ") is True
    assert dbmod.stats(conn)["open_found"] == 1
    dbmod.mark_resolved(conn, item_id)
    assert dbmod.list_items(conn) == []
