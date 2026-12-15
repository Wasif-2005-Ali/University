# Data

- `sample_items/` + `sample_items.json` — clearly labelled sample
  listings (photos from the project's test split) that the app loads on
  first run so matching can be tried immediately. Contacts point to a
  placeholder campus office address, never a real person.
- The full training dataset is not committed because of its size. It is
  rebuilt exactly with:

  ```bash
  python src/prepare_dataset.py --out data/dataset
  ```

  This downloads object crops from Open Images (CC BY 2.0) for
  backpack, book, bottle, handbag, headphones, laptop, mobile phone and
  umbrella, and CC-licensed wallet/keys photos via Openverse. The
  generated `data/dataset/manifest.csv` records every image's source,
  licence and attribution page, and the train/validation/test split
  (grouped by source photograph to prevent leakage).
- `data/lost_found.db` and `data/uploads/` are created at runtime and
  are git-ignored.
