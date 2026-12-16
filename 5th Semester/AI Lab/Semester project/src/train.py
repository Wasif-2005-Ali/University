"""Train the Lost & Found CNN and evaluate it on the unseen test split.

Usage:
    python src/train.py --data data/dataset --out model

Outputs (in --out):
    lost_found_cnn.npz   trained weights + metadata
    metrics.json         classification + retrieval metrics, per-class report
    training_history.json  per-epoch train/validation loss and accuracy
    confusion_matrix.png, training_curves.png
"""
from __future__ import annotations

import argparse
import copy
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image

from cnn import CLASSES, IMG_SIZE, Adam, LostFoundCNN, preprocess


def load_split(data: Path, split: str) -> tuple[np.ndarray, np.ndarray]:
    images, labels = [], []
    for idx, label in enumerate(CLASSES):
        folder = data / split / label
        for path in sorted(folder.glob("*.jpg")):
            img = Image.open(path).convert("RGB").resize((IMG_SIZE, IMG_SIZE), Image.LANCZOS)
            images.append(np.asarray(img, dtype=np.uint8))
            labels.append(idx)
    return np.stack(images), np.array(labels)


def augment(batch: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Lightweight augmentation: flip, small shifts, brightness/contrast.

    Applied only to training batches - validation and test images are
    never augmented, so the reported metrics reflect real photographs.
    """
    x = batch.astype(np.float32)
    flip = rng.random(x.shape[0]) < 0.5
    x[flip] = x[flip][:, :, ::-1, :]
    for i in range(x.shape[0]):
        dx, dy = rng.integers(-6, 7, size=2)
        x[i] = np.roll(np.roll(x[i], dy, axis=0), dx, axis=1)
    brightness = rng.uniform(0.85, 1.15, size=(x.shape[0], 1, 1, 1))
    contrast = rng.uniform(0.85, 1.15, size=(x.shape[0], 1, 1, 1))
    x = (x - 127.5) * contrast + 127.5
    x = x * brightness
    return np.clip(x, 0, 255).astype(np.uint8)


def evaluate(model: LostFoundCNN, x: np.ndarray, y: np.ndarray,
             batch: int = 64) -> tuple[np.ndarray, np.ndarray]:
    proba = np.concatenate(
        [model.predict_proba(preprocess(x[i:i + batch])) for i in range(0, len(x), batch)]
    )
    return proba.argmax(axis=1), proba


def embeddings(model: LostFoundCNN, x: np.ndarray, batch: int = 64) -> np.ndarray:
    return np.concatenate(
        [model.embed(preprocess(x[i:i + batch])) for i in range(0, len(x), batch)]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/dataset")
    parser.add_argument("--out", default="model")
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--lr", type=float, default=2e-3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--init", default="")
    args = parser.parse_args()

    data, out = Path(args.data), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    x_train, y_train = load_split(data, "train")
    x_val, y_val = load_split(data, "val")
    x_test, y_test = load_split(data, "test")
    print(f"train={len(x_train)} val={len(x_val)} test={len(x_test)}")

    # Class weights counter the imbalance (e.g. fewer umbrella images).
    counts = np.bincount(y_train, minlength=len(CLASSES)).astype(np.float32)
    class_weight = len(y_train) / (len(CLASSES) * np.maximum(counts, 1))
    sample_weight = class_weight[y_train]
    sample_weight /= sample_weight.mean()

    if args.init:
        model, _ = LostFoundCNN.load(args.init)
        print(f"resumed from {args.init}")
    else:
        model = LostFoundCNN(seed=args.seed)
    print(f"parameters: {model.count_params():,}")
    optimiser = Adam(model, lr=args.lr, weight_decay=1e-4)

    history, best_val, best_state, patience = [], -1.0, None, 0
    started = time.time()
    for epoch in range(1, args.epochs + 1):
        if epoch in (20, 32):  # step decay
            optimiser.lr *= 0.4
            print(f"  learning rate -> {optimiser.lr:.2e}")
        order = rng.permutation(len(x_train))
        losses, accs = [], []
        for i in range(0, len(order), args.batch):
            idx = order[i:i + args.batch]
            batch = augment(x_train[idx], rng)
            loss, acc = model.loss_and_grads(preprocess(batch), y_train[idx])
            # Scale gradients by mean class weight of the batch.
            scale = float(sample_weight[idx].mean())
            for layer in model.layers:
                layer.dW *= scale
                layer.db *= scale
            optimiser.step(model)
            losses.append(loss)
            accs.append(acc)
        val_pred, _ = evaluate(model, x_val, y_val)
        val_acc = float(np.mean(val_pred == y_val))
        history.append({
            "epoch": epoch,
            "train_loss": float(np.mean(losses)),
            "train_acc": float(np.mean(accs)),
            "val_acc": val_acc,
            "lr": optimiser.lr,
        })
        print(f"epoch {epoch:3d}  loss={np.mean(losses):.4f}  "
              f"train_acc={np.mean(accs):.3f}  val_acc={val_acc:.3f}  "
              f"({time.time() - started:.0f}s)")
        if val_acc > best_val:
            best_val, patience = val_acc, 0
            model.save(out / "lost_found_cnn.npz")  # checkpoint best-so-far
            best_state = [(
                l.W.copy(), l.b.copy(),
                l.running_mean.copy() if hasattr(l, "running_mean") else None,
                l.running_var.copy() if hasattr(l, "running_var") else None,
            ) for l in model.layers]
        else:
            patience += 1
            if patience >= 14:
                print("early stopping")
                break

    if best_state is not None:
        for layer, (w, b, rm, rv) in zip(model.layers, best_state):
            layer.W, layer.b = w, b
            if rm is not None:
                layer.running_mean, layer.running_var = rm, rv
    print(f"best validation accuracy: {best_val:.3f}")

    # ---------------- evaluation on the unseen test split ----------------
    from sklearn.metrics import (accuracy_score, classification_report,
                                 confusion_matrix, precision_recall_fscore_support)

    test_pred, test_proba = evaluate(model, x_test, y_test)
    precision, recall, f1, support = precision_recall_fscore_support(
        y_test, test_pred, labels=range(len(CLASSES)), zero_division=0)
    metrics = {
        "test_images": int(len(x_test)),
        "accuracy": float(accuracy_score(y_test, test_pred)),
        "macro_precision": float(precision.mean()),
        "macro_recall": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "best_val_accuracy": float(best_val),
        "per_class": {
            CLASSES[i]: {
                "precision": float(precision[i]), "recall": float(recall[i]),
                "f1": float(f1[i]), "support": int(support[i]),
            } for i in range(len(CLASSES))
        },
        "confusion_matrix": confusion_matrix(
            y_test, test_pred, labels=range(len(CLASSES))).tolist(),
        "classes": CLASSES,
        "dataset_sizes": {"train": int(len(x_train)), "val": int(len(x_val)),
                          "test": int(len(x_test))},
        "parameters": model.count_params(),
        "training_seconds": round(time.time() - started, 1),
        "epochs_run": len(history),
    }

    # Retrieval evaluation: each test image queries the training embeddings
    # with KNN (cosine).  Recall@k = a same-category item appears in top k.
    from sklearn.neighbors import NearestNeighbors

    train_emb = embeddings(model, x_train)
    test_emb = embeddings(model, x_test)
    knn = NearestNeighbors(n_neighbors=5, metric="cosine").fit(train_emb)
    _, neighbours = knn.kneighbors(test_emb)
    neighbour_labels = y_train[neighbours]
    metrics["retrieval"] = {
        "recall_at_1": float(np.mean(neighbour_labels[:, 0] == y_test)),
        "recall_at_5": float(np.mean([y_test[i] in neighbour_labels[i]
                                       for i in range(len(y_test))])),
    }
    print(json.dumps({k: metrics[k] for k in
                      ("accuracy", "macro_precision", "macro_recall", "macro_f1",
                       "retrieval")}, indent=2))
    print(classification_report(y_test, test_pred, target_names=CLASSES,
                                zero_division=0))

    model.save(out / "lost_found_cnn.npz", meta={
        "classes": CLASSES, "img_size": IMG_SIZE,
        "accuracy": metrics["accuracy"], "macro_f1": metrics["macro_f1"],
    })
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    (out / "training_history.json").write_text(json.dumps(history, indent=2))

    # ---------------- plots ----------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cm = np.array(metrics["confusion_matrix"])
    fig, ax = plt.subplots(figsize=(8, 6.5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(CLASSES)), [c.replace("_", " ") for c in CLASSES],
                  rotation=40, ha="left", fontsize=9)
    ax.set_yticks(range(len(CLASSES)), [c.replace("_", " ") for c in CLASSES], fontsize=9)
    ax.set_xlabel("Predicted label"); ax.set_ylabel("True label")
    ax.set_title(f"Confusion matrix - test set (accuracy {metrics['accuracy']:.1%})")
    for i in range(len(CLASSES)):
        for j in range(len(CLASSES)):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=9,
                        color="white" if cm[i, j] > cm.max() / 2 else "black")
    fig.tight_layout(); fig.savefig(out / "confusion_matrix.png", dpi=200)
    plt.close(fig)

    epochs = [h["epoch"] for h in history]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].plot(epochs, [h["train_loss"] for h in history], color="#0f766e")
    axes[0].set_xlabel("Epoch"); axes[0].set_ylabel("Training loss")
    axes[0].set_title("Training loss"); axes[0].grid(alpha=0.3)
    axes[1].plot(epochs, [h["train_acc"] for h in history], label="Train", color="#0f766e")
    axes[1].plot(epochs, [h["val_acc"] for h in history], label="Validation", color="#b45309")
    axes[1].set_xlabel("Epoch"); axes[1].set_ylabel("Accuracy")
    axes[1].set_title("Accuracy"); axes[1].grid(alpha=0.3); axes[1].legend()
    fig.tight_layout(); fig.savefig(out / "training_curves.png", dpi=200)
    plt.close(fig)
    print(f"saved model + metrics to {out}")


if __name__ == "__main__":
    main()
