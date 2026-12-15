# Data

The app ships with **no sample or dummy listings**. It starts with an
empty database, and all data is created by real user reports submitted
through the app:

- `data/lost_found.db` — SQLite database of lost/found reports, created
  automatically on first run (git-ignored).
- `data/uploads/` — photographs uploaded with user reports, created at
  runtime (git-ignored).

The CNN training dataset is separate from the app's report data and is
not committed because of its size. It is rebuilt exactly with:

```bash
python src/prepare_dataset.py --out data/dataset
```

This downloads object crops from Open Images (CC BY 2.0) for backpack,
book, bottle, handbag, headphones, laptop, mobile phone and umbrella,
and CC-licensed wallet/keys photos via Openverse. The generated
`data/dataset/manifest.csv` records every image's source, licence and
attribution page, and the train/validation/test split (grouped by source
photograph to prevent leakage).
