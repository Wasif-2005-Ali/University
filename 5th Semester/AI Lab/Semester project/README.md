# Lost & Found AI

An AI-powered lost-and-found platform for a university campus. Users report
a lost or found item with a photograph; a **convolutional neural network
(CNN)** recognises the item category and produces an image embedding, and
**K-nearest neighbours (KNN)** over those embeddings retrieves the most
similar reports of the opposite type. Contact details stay hidden until a
claimant answers the reporter's verification question.

**Artificial Intelligence CCA Project** — Air University, Kamra Campus
(BSCS-F24B)

| | |
|---|---|
| Group members | Wasif Ali (245187), Haseeb Shah (245391) |
| Instructor | Mustajab Hussain |
| Algorithms | CNN (computer vision) + KNN (machine learning) — both from the permitted list; no ready-made AI service |
| Interface | Streamlit web app (Python) |

## Features

- Report lost / found items with a photo, location, date and description
- CNN category recognition for 10 item types: backpack, book, bottle,
  handbag, headphones, keys, laptop, mobile phone, umbrella, wallet
- Instant top-5 match suggestions with an explainable score
  (image similarity 65%, category 20%, location 10%, date 5%)
- Grouped categories — Electronics & Gadgets, Stationery, Clothing,
  Bags & Accessories, Documents & Cards, Other — with a write-your-own
  category option for anything unusual
- Welcome screen: continue as guest with no sign-in, or log in as admin
- Locations list (Cafe, Parking, Library, Sports Complex, Other)
  with an Other option to write any place
- Admin panel (password protected): add/edit/disable categories and
  locations, review
  every report, mark resolved, delete fake listings, board statistics
- Browse and search open reports by type, category and keyword
- Privacy-safe claim flow: contact details are revealed only after the
  claimant answers a verification question (answer stored as a hash)
- Model & evaluation page with test metrics, confusion matrix and
  per-category results

## Run it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Then open the URL Streamlit prints (usually http://localhost:8501).
For the admin panel, set an `ADMIN_PASSWORD` environment variable locally
(or a Streamlit secret named `ADMIN_PASSWORD` when deployed); guests never
need a password.
The app starts with an empty database — there are no sample or dummy
listings. Every report shown is submitted by a real user through the
**Report Lost Item** / **Report Found Item** pages, and AI matching
starts working as soon as reports exist on both sides.

## How it works

```
photo -> resize/normalise -> CNN -> category + 128-d embedding
embedding -> KNN (cosine) over opposite-type reports
          -> combined score (image/category/location/date)
          -> top-5 candidates -> verification question -> contact revealed
```

The CNN (4 convolutional blocks, global average pooling, 128-unit
embedding layer, softmax classifier; 259,594 parameters) is implemented
and trained from scratch in NumPy (`src/cnn.py`). This keeps the solution
inside the permitted algorithm list, makes every step explainable, and
produces a model file of a few MB that runs on a free CPU-only deployment.

## Dataset and training

Training images come from openly licensed sources — object crops from
[Open Images](https://storage.googleapis.com/openimages/web/index.html)
(CC BY 2.0) for 8 categories and CC-licensed images via
[Openverse](https://openverse.org) for `wallet` and `keys`. Images are
split into train/validation/test **by source photograph** so no photo can
leak between splits; every image's source and licence are recorded in the
dataset manifest.

```bash
python src/prepare_dataset.py --out data/dataset   # download + build dataset
python src/train.py --data data/dataset --out model  # train + evaluate
python -m pytest tests -q                            # unit tests
```

Evaluation is on the unseen test split: accuracy, macro precision /
recall / F1, a confusion matrix, and KNN retrieval Recall@1 / Recall@5.
See `model/metrics.json` for the exact numbers of the shipped model.

## Repository layout

```
app.py                  Streamlit application
src/cnn.py              CNN implementation (NumPy, from scratch)
src/matching.py         KNN retrieval + explainable match scoring
src/db.py               PostgreSQL (Neon, permanent) in deployment / SQLite locally storage + verification-claim logic
src/prepare_dataset.py  dataset download/build from open sources
src/train.py            training + evaluation + plots
model/                  trained weights, metrics, confusion matrix, curves
data/                   runtime database + uploaded report photos (created on first run)
docs/report/            project report (PDF + DOCX)
docs/slides/            presentation (PPTX)
docs/screenshots/       UI screenshots used in the report
docs/workflow_diagram.png, docs/cnn_architecture.png
tests/                  unit tests (CNN gradients, matching, database)
requirements.txt        app dependencies
```

## Limitations

- The CNN auto-recognises 10 common categories; other grouped/admin-added
  categories are selected manually, and photo matching still works for them.
- Visual similarity is not proof of ownership — the verification question
  and a physical check complete the handover.
- Training photos come from public datasets, so very dark or blurry
  campus photos may match less reliably.

## References

- Open Images dataset — https://storage.googleapis.com/openimages/web/index.html
- Openverse API — https://api.openverse.org
- Streamlit documentation — https://docs.streamlit.io
- scikit-learn (KNN, metrics) — https://scikit-learn.org


## Permanent database (deployment)

Set `DATABASE_URL` in Streamlit secrets to a PostgreSQL (Neon) connection
string and reports, photos, categories and locations are stored permanently
in the cloud database. Without it, the app uses a local SQLite file.


## Friendly claim flow

Lost reports have no verification question: the owner may add a private
identifying mark (nishani, never shown publicly) and a finder who leaves
their own contact sees the owner's contact directly. Found reports may set
a private detail question; close answers are accepted (dark black / kala
for black), failed claims are saved for the admin, and every reporter gets
a 6-digit manage code to mark their report reunited. If the code is
forgotten, the reporter can instead enter the phone/email given in the
report. The finder chooses whether their contact is public on the report
card or private, revealed only after a valid answer. The admin can delete
any report from its card or from the Admin Panel.
