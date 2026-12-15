"""Build the Lost & Found AI image dataset from openly licensed sources.

Sources
-------
1. Open Images (Google, CC BY 2.0) - validation + test bounding-box
   annotations are pooled, object crops are extracted for 8 categories.
2. Openverse API (CC-licensed Flickr/Wikimedia images) - used for the
   ``wallet`` and ``keys`` categories, which Open Images does not annotate.

Every image is recorded in ``manifest.csv`` with its source, licence and
attribution page.  Images are split into train/validation/test **by source
image id** so two crops of the same photograph can never leak across splits.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

OID_CLASSES = {
    "/m/01940j": "backpack",
    "/m/0bt_c3": "book",
    "/m/04dr76w": "bottle",
    "/m/080hkjn": "handbag",
    "/m/01b7fy": "headphones",
    "/m/01c648": "laptop",
    "/m/050k8": "mobile_phone",
    "/m/0hnnb": "umbrella",
}
OID_ANNOTATIONS = {
    "validation": "https://storage.googleapis.com/openimages/2018_04/validation/validation-annotations-bbox.csv",
    "test": "https://storage.googleapis.com/openimages/2018_04/test/test-annotations-bbox.csv",
}
OID_IMAGE_URL = "https://open-images-dataset.s3.amazonaws.com/{split}/{image_id}.jpg"
OPENVERSE_QUERIES = {
    "wallet": ["leather wallet", "wallet money", "bifold wallet"],
    "keys": ["keys keyring", "house keys bunch", "car keys"],
}
TITLE_FILTER = {
    "wallet": re.compile(r"wallet", re.I),
    "keys": re.compile(r"\bkeys?\b|keyring|keychain", re.I),
}
TITLE_EXCLUDE = re.compile(r"keyboard|monkey|donkey|turkey|hockey|whiskey", re.I)
UA = {"User-Agent": "LostFoundAI-student-project/1.0 (Air University CCA project)"}
IMG_SIZE = 96


def download(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def oid_candidates(cache: Path, per_class: int, rng: random.Random) -> list[dict]:
    """Collect bounding boxes for the 8 Open Images categories."""
    by_class: dict[str, list[dict]] = defaultdict(list)
    for split, url in OID_ANNOTATIONS.items():
        local = cache / f"oid_{split}_bbox.csv"
        if not local.exists():
            print(f"downloading {split} annotations ...")
            local.write_bytes(download(url, timeout=180))
        with local.open(newline="") as fh:
            for row in csv.DictReader(fh):
                label = OID_CLASSES.get(row["LabelName"])
                if not label or row["IsGroupOf"] != "0" or row["IsDepiction"] != "0":
                    continue
                xmin, xmax = float(row["XMin"]), float(row["XMax"])
                ymin, ymax = float(row["YMin"]), float(row["YMax"])
                w, h = xmax - xmin, ymax - ymin
                # Keep boxes that are large and clear enough to recognise.
                if w < 0.12 or h < 0.12 or not (0.25 <= w / h <= 4.0):
                    continue
                if row["IsOccluded"] == "1" and w * h < 0.08:
                    continue
                by_class[label].append(
                    {
                        "label": label,
                        "source": "Open Images",
                        "split_pool": split,
                        "image_id": row["ImageID"],
                        "box": (xmin, ymin, xmax, ymax),
                        "licence": "CC BY 2.0",
                        "attribution": f"https://storage.googleapis.com/openimages/web/index.html",
                    }
                )
    selected: list[dict] = []
    for label, items in sorted(by_class.items()):
        rng.shuffle(items)
        # At most two crops from the same photograph.
        per_image: dict[str, int] = defaultdict(int)
        chosen = []
        for item in items:
            if per_image[item["image_id"]] >= 2:
                continue
            per_image[item["image_id"]] += 1
            chosen.append(item)
            if len(chosen) >= per_class:
                break
        print(f"  {label}: {len(chosen)} crops from {len(per_image)} images")
        selected.extend(chosen)
    return selected


def openverse_candidates(per_class: int) -> list[dict]:
    selected: list[dict] = []
    for label, queries in OPENVERSE_QUERIES.items():
        seen: set[str] = set()
        chosen: list[dict] = []
        for query in queries:
            for page in range(1, 11):
                if len(chosen) >= per_class:
                    break
                time.sleep(3.5)  # stay inside the anonymous Openverse rate limit
                params = urllib.parse.urlencode(
                    {
                        "q": query,
                        "page": page,
                        "page_size": 20,
                        "fields": "id,title,url,license,license_version,foreign_landing_url,creator",
                        "filter_dead": "false",
                    }
                )
                try:
                    data = json.loads(download(f"https://api.openverse.org/v1/images/?{params}"))
                except Exception as exc:  # noqa: BLE001
                    print(f"  openverse {query} p{page}: {exc}")
                    continue
                for res in data.get("results", []):
                    title = res.get("title") or ""
                    if res["id"] in seen:
                        continue
                    if not TITLE_FILTER[label].search(title) or TITLE_EXCLUDE.search(title):
                        continue
                    seen.add(res["id"])
                    chosen.append(
                        {
                            "label": label,
                            "source": "Openverse",
                            "split_pool": "openverse",
                            "image_id": res["id"],
                            "url": res["url"],
                            "licence": f"CC {res.get('license', '').upper()} {res.get('license_version', '')}".strip(),
                            "attribution": res.get("foreign_landing_url") or "",
                        }
                    )
                    if len(chosen) >= per_class:
                        break
        print(f"  {label}: {len(chosen)} images from Openverse")
        selected.extend(chosen[:per_class])
    return selected


def fetch_and_crop(item: dict) -> Image.Image | None:
    try:
        if item["source"] == "Open Images":
            url = OID_IMAGE_URL.format(split=item["split_pool"], image_id=item["image_id"])
            img = Image.open(io.BytesIO(download(url))).convert("RGB")
            xmin, ymin, xmax, ymax = item["box"]
            w, h = img.size
            # 8% context margin around the object.
            mx, my = 0.08 * (xmax - xmin), 0.08 * (ymax - ymin)
            box = (
                max(0, int((xmin - mx) * w)),
                max(0, int((ymin - my) * h)),
                min(w, int((xmax + mx) * w)),
                min(h, int((ymax + my) * h)),
            )
            img = img.crop(box)
        else:
            img = Image.open(io.BytesIO(download(item["url"]))).convert("RGB")
            # Centre square crop - the titled object is normally central.
            w, h = img.size
            side = min(w, h)
            img = img.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
        if min(img.size) < 40:
            return None
        return img.resize((IMG_SIZE, IMG_SIZE), Image.LANCZOS)
    except Exception:  # noqa: BLE001 - dead links are expected in web data
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="data/dataset", help="output dataset directory")
    parser.add_argument("--cache", default="data/cache", help="annotation cache directory")
    parser.add_argument("--per-class", type=int, default=220)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    out, cache = Path(args.out), Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)

    print("Collecting Open Images candidates ...")
    items = oid_candidates(cache, args.per_class, rng)
    print("Collecting Openverse candidates ...")
    items += openverse_candidates(args.per_class)

    print(f"Downloading {len(items)} images ...")
    with ThreadPoolExecutor(max_workers=16) as pool:
        images = list(pool.map(fetch_and_crop, items))

    ok = [(item, img) for item, img in zip(items, images) if img is not None]
    print(f"Downloaded OK: {len(ok)} / {len(items)}")

    # Split by source image id (group split) - stratified per class.
    by_label: dict[str, list[tuple[dict, Image.Image]]] = defaultdict(list)
    for item, img in ok:
        by_label[item["label"]].append((item, img))

    manifest: list[dict] = []
    for label, entries in sorted(by_label.items()):
        ids = sorted({e[0]["image_id"] for e in entries})
        rng.shuffle(ids)
        n = len(ids)
        split_of = {}
        for i, image_id in enumerate(ids):
            split_of[image_id] = "train" if i < 0.70 * n else ("val" if i < 0.85 * n else "test")
        counters: dict[str, int] = defaultdict(int)
        for item, img in entries:
            split = split_of[item["image_id"]]
            counters[split] += 1
            rel = Path(split) / label / f"{label}_{counters[split]:04d}.jpg"
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            img.save(dest, quality=90)
            manifest.append(
                {
                    "path": str(rel),
                    "label": label,
                    "split": split,
                    "source": item["source"],
                    "source_image_id": item["image_id"],
                    "licence": item["licence"],
                    "attribution": item["attribution"],
                }
            )
        print(f"  {label}: train={counters['train']} val={counters['val']} test={counters['test']}")

    with (out / "manifest.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(manifest[0].keys()))
        writer.writeheader()
        writer.writerows(manifest)
    print(f"Dataset written to {out} ({len(manifest)} images)")


if __name__ == "__main__":
    main()
