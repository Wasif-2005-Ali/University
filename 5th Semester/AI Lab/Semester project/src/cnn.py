"""A small convolutional neural network implemented in NumPy.

Why from scratch?  The project brief allows CNN as the computer-vision
algorithm and forbids substituting a ready-made AI service.  Implementing
the network directly (convolution via im2col, max-pooling, a fully
connected embedding layer and a softmax classifier, trained with Adam)
keeps the whole solution inside the permitted algorithm list, makes every
step explainable in the viva, and produces a model file of a few MB that
runs on a free CPU-only deployment - no GPU and no heavy framework.

Architecture (input 80x80x3)::

    Conv 32 @3x3 -> ReLU -> MaxPool 2x2      (40x40x32)
    Conv 64 @3x3 -> ReLU -> MaxPool 2x2      (20x20x64)
    Conv 128 @3x3 -> ReLU -> MaxPool 2x2     (10x10x128)
    Conv 128 @3x3 -> ReLU -> GlobalAvgPool   (128)
    Dense 128 -> ReLU -> Dropout             (128)  <- image embedding
    Dense num_classes -> Softmax             (10)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

IMG_SIZE = 80
CLASSES = [
    "bag", "book", "bottle", "card", "cloth_item", "headphone",
    "keys", "laptop", "mobile_phone", "wallet", "watch",
]


# ---------------------------------------------------------------- layers
def im2col(x: np.ndarray, kh: int, kw: int) -> np.ndarray:
    """(N,H,W,C) padded input -> (N*H*W, kh*kw*C) patch matrix."""
    n, h, w, c = x.shape
    oh, ow = h - kh + 1, w - kw + 1
    s = x.strides
    patches = np.lib.stride_tricks.as_strided(
        x, shape=(n, oh, ow, kh, kw, c),
        strides=(s[0], s[1], s[2], s[1], s[2], s[3]),
    )
    return patches.reshape(n * oh * ow, kh * kw * c)


def col2im(cols: np.ndarray, shape: tuple, kh: int, kw: int) -> np.ndarray:
    n, h, w, c = shape
    oh, ow = h - kh + 1, w - kw + 1
    cols = cols.reshape(n, oh, ow, kh, kw, c)
    dx = np.zeros(shape, dtype=cols.dtype)
    for i in range(kh):
        for j in range(kw):
            dx[:, i:i + oh, j:j + ow, :] += cols[:, :, :, i, j, :]
    return dx


class Conv2D:
    def __init__(self, cin: int, cout: int, rng: np.random.Generator):
        scale = np.sqrt(2.0 / (3 * 3 * cin))  # He initialisation
        self.W = (rng.standard_normal((3 * 3 * cin, cout)) * scale).astype(np.float32)
        self.b = np.zeros(cout, dtype=np.float32)
        self.cin, self.cout = cin, cout

    def forward(self, x: np.ndarray) -> np.ndarray:
        self.x_shape = x.shape
        xp = np.pad(x, ((0, 0), (1, 1), (1, 1), (0, 0)))
        self.cols = im2col(xp, 3, 3)
        out = self.cols @ self.W + self.b
        n, h, w, _ = x.shape
        return out.reshape(n, h, w, self.cout)

    def backward(self, dout: np.ndarray) -> np.ndarray:
        n, h, w, _ = self.x_shape
        d = dout.reshape(n * h * w, self.cout)
        self.dW = self.cols.T @ d
        self.db = d.sum(axis=0)
        dcols = d @ self.W.T
        dxp = col2im(dcols, (n, h + 2, w + 2, self.cin), 3, 3)
        return dxp[:, 1:-1, 1:-1, :]


class MaxPool2D:
    def forward(self, x: np.ndarray) -> np.ndarray:
        n, h, w, c = x.shape
        self.x_shape = x.shape
        xr = x.reshape(n, h // 2, 2, w // 2, 2, c)
        out = xr.max(axis=(2, 4))
        mask = (xr == out[:, :, None, :, None, :]).astype(np.float32)
        # Split the gradient evenly if a 2x2 window ties for the maximum.
        self.mask = mask / mask.sum(axis=(2, 4), keepdims=True)
        return out

    def backward(self, dout: np.ndarray) -> np.ndarray:
        dxr = self.mask * dout[:, :, None, :, None, :]
        n, h, w, c = self.x_shape
        return dxr.reshape(n, h, w, c)


class Dense:
    def __init__(self, din: int, dout: int, rng: np.random.Generator):
        scale = np.sqrt(2.0 / din)
        self.W = (rng.standard_normal((din, dout)) * scale).astype(np.float32)
        self.b = np.zeros(dout, dtype=np.float32)

    def forward(self, x: np.ndarray) -> np.ndarray:
        self.x = x
        return x @ self.W + self.b

    def backward(self, dout: np.ndarray) -> np.ndarray:
        self.dW = self.x.T @ dout
        self.db = dout.sum(axis=0)
        return dout @ self.W.T


def relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(x, 0)


class BatchNorm:
    """Batch normalisation over channels (works for 4-D and 2-D inputs).

    ``W``/``b`` hold the learnable scale (gamma) and shift (beta) so the
    optimiser and persistence code can treat every layer uniformly.
    Running statistics are used at inference time.
    """

    def __init__(self, channels: int, momentum: float = 0.9, eps: float = 1e-5):
        self.W = np.ones(channels, dtype=np.float32)
        self.b = np.zeros(channels, dtype=np.float32)
        self.running_mean = np.zeros(channels, dtype=np.float32)
        self.running_var = np.ones(channels, dtype=np.float32)
        self.momentum, self.eps = momentum, eps

    def forward(self, x: np.ndarray, train: bool = False) -> np.ndarray:
        self.x_shape = x.shape
        xf = x.reshape(-1, x.shape[-1])
        if train:
            mean = xf.mean(axis=0)
            var = xf.var(axis=0)
            self.running_mean = (self.momentum * self.running_mean
                                 + (1 - self.momentum) * mean).astype(np.float32)
            self.running_var = (self.momentum * self.running_var
                                + (1 - self.momentum) * var).astype(np.float32)
        else:
            mean, var = self.running_mean, self.running_var
        self.inv_std = 1.0 / np.sqrt(var + self.eps)
        self.x_hat = (xf - mean) * self.inv_std
        out = self.x_hat * self.W + self.b
        return out.reshape(self.x_shape).astype(np.float32)

    def backward(self, dout: np.ndarray) -> np.ndarray:
        d = dout.reshape(-1, dout.shape[-1])
        x_hat = self.x_hat
        n = d.shape[0]
        self.dW = (d * x_hat).sum(axis=0).astype(np.float32)
        self.db = d.sum(axis=0).astype(np.float32)
        dx_hat = d * self.W
        dx = (self.inv_std / n) * (
            n * dx_hat - dx_hat.sum(axis=0)
            - x_hat * (dx_hat * x_hat).sum(axis=0)
        )
        return dx.reshape(self.x_shape).astype(np.float32)


# ---------------------------------------------------------------- network
class LostFoundCNN:
    def __init__(self, num_classes: int = len(CLASSES), seed: int = 42):
        rng = np.random.default_rng(seed)
        self.conv1 = Conv2D(3, 32, rng)
        self.bn1 = BatchNorm(32)
        self.conv2 = Conv2D(32, 64, rng)
        self.bn2 = BatchNorm(64)
        self.conv3 = Conv2D(64, 128, rng)
        self.bn3 = BatchNorm(128)
        self.conv4 = Conv2D(128, 128, rng)
        self.bn4 = BatchNorm(128)
        self.fc1 = Dense(128, 128, rng)
        self.bn5 = BatchNorm(128)
        self.fc2 = Dense(128, num_classes, rng)
        self.pools = [MaxPool2D() for _ in range(3)]
        self.layers = [self.conv1, self.bn1, self.conv2, self.bn2,
                       self.conv3, self.bn3, self.conv4, self.bn4,
                       self.fc1, self.bn5, self.fc2]
        self.rng = rng
        self.dropout_p = 0.30

    # -- forward passes -------------------------------------------------
    def _features(self, x: np.ndarray, train: bool) -> np.ndarray:
        """Return the 128-d embedding (penultimate layer activations)."""
        self.cache = {}
        h = relu(self.bn1.forward(self.conv1.forward(x), train)); self.cache["c1"] = h
        h = self.pools[0].forward(h)
        h = relu(self.bn2.forward(self.conv2.forward(h), train)); self.cache["c2"] = h
        h = self.pools[1].forward(h)
        h = relu(self.bn3.forward(self.conv3.forward(h), train)); self.cache["c3"] = h
        h = self.pools[2].forward(h)
        h = relu(self.bn4.forward(self.conv4.forward(h), train)); self.cache["c4"] = h
        self.cache["gap_shape"] = h.shape
        h = h.mean(axis=(1, 2))                      # global average pooling
        h = relu(self.bn5.forward(self.fc1.forward(h), train)); self.cache["fc1"] = h
        if train:
            keep = 1.0 - self.dropout_p
            self.cache["drop"] = (self.rng.random(h.shape) < keep).astype(np.float32) / keep
            h = h * self.cache["drop"]
        return h

    def forward(self, x: np.ndarray, train: bool = False) -> np.ndarray:
        emb = self._features(x, train)
        return self.fc2.forward(emb)

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        logits = self.forward(x)
        logits = logits - logits.max(axis=1, keepdims=True)
        exp = np.exp(logits)
        return exp / exp.sum(axis=1, keepdims=True)

    def embed(self, x: np.ndarray) -> np.ndarray:
        """L2-normalised 128-d embedding used for KNN similarity search."""
        emb = self._features(x, train=False)
        norm = np.linalg.norm(emb, axis=1, keepdims=True)
        return emb / np.maximum(norm, 1e-8)

    # -- training -------------------------------------------------------
    def loss_and_grads(self, x: np.ndarray, y: np.ndarray,
                       label_smoothing: float = 0.05) -> tuple[float, float]:
        n = x.shape[0]
        logits = self.forward(x, train=True)
        logits_s = logits - logits.max(axis=1, keepdims=True)
        exp = np.exp(logits_s)
        proba = exp / exp.sum(axis=1, keepdims=True)

        k = proba.shape[1]
        target = np.full_like(proba, label_smoothing / k)
        target[np.arange(n), y] += 1.0 - label_smoothing
        loss = -np.sum(target * np.log(np.maximum(proba, 1e-9))) / n
        acc = float(np.mean(proba.argmax(axis=1) == y))

        d = (proba - target) / n
        d = self.fc2.backward(d)
        d = d * self.cache["drop"]
        d = d * (self.cache["fc1"] > 0)
        d = self.fc1.backward(self.bn5.backward(d))
        hh, ww = self.cache["gap_shape"][1], self.cache["gap_shape"][2]
        d = np.broadcast_to(d[:, None, None, :] / (hh * ww), self.cache["gap_shape"]).copy()
        d = d * (self.cache["c4"] > 0)
        d = self.conv4.backward(self.bn4.backward(d))
        d = self.pools[2].backward(d)
        d = d * (self.cache["c3"] > 0)
        d = self.conv3.backward(self.bn3.backward(d))
        d = self.pools[1].backward(d)
        d = d * (self.cache["c2"] > 0)
        d = self.conv2.backward(self.bn2.backward(d))
        d = self.pools[0].backward(d)
        d = d * (self.cache["c1"] > 0)
        self.conv1.backward(self.bn1.backward(d))
        return float(loss), acc

    def params_and_grads(self):
        for layer in self.layers:
            yield layer, "W", layer.dW
            yield layer, "b", layer.db

    def count_params(self) -> int:
        return int(sum(l.W.size + l.b.size for l in self.layers))

    # -- persistence ----------------------------------------------------
    def save(self, path: str | Path, meta: dict | None = None) -> None:
        arrays = {}
        for i, layer in enumerate(self.layers):
            arrays[f"layer{i}_W"] = layer.W
            arrays[f"layer{i}_b"] = layer.b
            if hasattr(layer, "running_mean"):
                arrays[f"layer{i}_running_mean"] = layer.running_mean
                arrays[f"layer{i}_running_var"] = layer.running_var
        arrays["meta"] = np.array(json.dumps(meta or {}))
        np.savez_compressed(path, **arrays)

    @classmethod
    def load(cls, path: str | Path) -> tuple["LostFoundCNN", dict]:
        data = np.load(path, allow_pickle=False)
        meta = json.loads(str(data["meta"])) if "meta" in data else {}
        model = cls(num_classes=len(meta.get("classes", CLASSES)))
        for i, layer in enumerate(model.layers):
            layer.W = data[f"layer{i}_W"].astype(np.float32)
            layer.b = data[f"layer{i}_b"].astype(np.float32)
            if hasattr(layer, "running_mean") and f"layer{i}_running_mean" in data:
                layer.running_mean = data[f"layer{i}_running_mean"].astype(np.float32)
                layer.running_var = data[f"layer{i}_running_var"].astype(np.float32)
        return model, meta


class Adam:
    def __init__(self, model: LostFoundCNN, lr: float = 1e-3, weight_decay: float = 1e-4):
        self.lr, self.wd = lr, weight_decay
        self.t = 0
        self.m, self.v = {}, {}
        for layer in model.layers:
            for name in ("W", "b"):
                key = (id(layer), name)
                self.m[key] = np.zeros_like(getattr(layer, name))
                self.v[key] = np.zeros_like(getattr(layer, name))

    def step(self, model: LostFoundCNN) -> None:
        self.t += 1
        b1, b2, eps = 0.9, 0.999, 1e-8
        for layer, name, grad in model.params_and_grads():
            # No weight decay on biases or batch-norm scale/shift.
            if name == "W" and self.wd and not hasattr(layer, "running_mean"):
                grad = grad + self.wd * getattr(layer, name)
            key = (id(layer), name)
            self.m[key] = b1 * self.m[key] + (1 - b1) * grad
            self.v[key] = b2 * self.v[key] + (1 - b2) * grad ** 2
            m_hat = self.m[key] / (1 - b1 ** self.t)
            v_hat = self.v[key] / (1 - b2 ** self.t)
            param = getattr(layer, name)
            param -= self.lr * m_hat / (np.sqrt(v_hat) + eps)


def preprocess(images: np.ndarray) -> np.ndarray:
    """uint8 (N,80,80,3) -> float32 normalised with fixed constants.

    Fixed constants (not dataset statistics) are used so preprocessing can
    never leak information from the test set into training.
    """
    return (images.astype(np.float32) / 255.0 - 0.5) * 2.0
