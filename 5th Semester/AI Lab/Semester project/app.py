"""Lost & Found AI - Streamlit application.

Run with:  streamlit run app.py

A CNN (src/cnn.py) recognises the item category and produces an image
embedding; KNN over those embeddings (src/matching.py) retrieves the most
similar reports of the opposite type.  Contact details stay hidden until
a claimant answers the reporter's verification question.
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import date
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from cnn import CLASSES, IMG_SIZE, LostFoundCNN, preprocess  # noqa: E402
import db as dbmod  # noqa: E402
from matching import rank_matches  # noqa: E402

DATA_DIR = ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "lost_found.db"
MODEL_PATH = ROOT / "model" / "lost_found_cnn.npz"
METRICS_PATH = ROOT / "model" / "metrics.json"

DISPLAY = {c: c.replace("_", " ").title() for c in CLASSES}
LOCATIONS = ["Main Library", "CS Block", "Cafeteria", "Auditorium",
             "Sports Complex", "Parking Area", "Admin Block",
             "Lecture Hall 3", "Hostel Gate", "Other"]

st.set_page_config(page_title="Lost & Found AI", layout="wide",
                   initial_sidebar_state="expanded")

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.2rem; max-width: 1180px;}
    .hero {background: linear-gradient(120deg, #0b3b4f, #0f766e);
           color: white; padding: 1.6rem 1.8rem; border-radius: 14px;
           margin-bottom: 1.2rem;}
    .hero h1 {margin: 0; font-size: 2rem; color: white;}
    .hero p {margin: 0.35rem 0 0; opacity: 0.92;}
    .card {border: 1px solid #d9e2e8; border-radius: 12px; padding: 0.9rem;
           background: #ffffff; height: 100%;}
    .badge {display: inline-block; padding: 0.12rem 0.55rem; border-radius: 999px;
            font-size: 0.78rem; font-weight: 600;}
    .badge-lost {background: #fee2e2; color: #991b1b;}
    .badge-found {background: #dcfce7; color: #166534;}
    .badge-high {background: #0f766e; color: white;}
    .badge-medium {background: #f59e0b; color: white;}
    .badge-low {background: #94a3b8; color: white;}
    .muted {color: #64748b; font-size: 0.88rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ model
@st.cache_resource
def load_model() -> tuple[LostFoundCNN, dict]:
    return LostFoundCNN.load(MODEL_PATH)


def analyse_image(image: Image.Image) -> dict:
    """CNN category prediction + embedding for one uploaded photograph."""
    model, _ = load_model()
    resized = image.convert("RGB").resize((IMG_SIZE, IMG_SIZE), Image.LANCZOS)
    batch = preprocess(np.asarray(resized, dtype=np.uint8)[None])
    proba = model.predict_proba(batch)[0]
    order = np.argsort(proba)[::-1]
    return {
        "category": CLASSES[int(order[0])],
        "confidence": float(proba[order[0]]),
        "top3": [(CLASSES[int(i)], float(proba[i])) for i in order[:3]],
        "embedding": model.embed(batch)[0],
    }


# ------------------------------------------------------------------ data
def get_conn():
    DATA_DIR.mkdir(exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = dbmod.connect(DB_PATH)
    if dbmod.stats(conn)["total"] == 0:
        seed_sample_items(conn)
    return conn


def seed_sample_items(conn) -> None:
    """Insert clearly-labelled sample listings so the demo works at once."""
    manifest_path = DATA_DIR / "sample_items.json"
    if not manifest_path.exists():
        return
    for entry in json.loads(manifest_path.read_text()):
        image_path = DATA_DIR / "sample_items" / entry["image"]
        if not image_path.exists():
            continue
        analysis = analyse_image(Image.open(image_path))
        dbmod.add_item(conn, {
            **entry,
            "image_path": str(image_path.relative_to(ROOT)),
            "predicted_category": analysis["category"],
            "prediction_confidence": analysis["confidence"],
            "is_sample": 1,
        }, embedding=analysis["embedding"])


def save_upload(image: Image.Image) -> str:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:12]}.jpg"
    image.convert("RGB").save(UPLOAD_DIR / name, quality=90)
    return str((UPLOAD_DIR / name).relative_to(ROOT))


def show_matches(query: dict, embedding: np.ndarray, conn, opposite: str) -> None:
    candidates = dbmod.list_items(conn, report_type=opposite)
    if not candidates:
        st.info(f"No open {opposite} reports yet - your report will be matched "
                "automatically when one is added.")
        return
    results = rank_matches(query, embedding, candidates,
                           dbmod.embeddings_of(candidates), top_n=5)
    st.subheader(f"Top possible matches ({opposite} reports)")
    for result in results:
        score = result["score"]
        cols = st.columns([1, 2.2, 1.2])
        with cols[0]:
            if result.get("image_path") and (ROOT / result["image_path"]).exists():
                st.image(str(ROOT / result["image_path"]), width="stretch")
        with cols[1]:
            st.markdown(
                f"**{result['title']}** &nbsp; "
                f"<span class='badge badge-{result['band'].lower()}'>"
                f"{result['band']} match</span>",
                unsafe_allow_html=True)
            st.markdown(
                f"<span class='muted'>{DISPLAY.get(result['category'], result['category'])}"
                f" · {result['location']} · {result['item_date']}</span>",
                unsafe_allow_html=True)
            st.write(result.get("description") or "")
            st.caption(
                f"Why this match: image similarity {score['image']:.0%}, "
                f"category {'same' if score['category'] else 'different'}, "
                f"location {'same' if score['location'] else 'different'}, "
                f"date closeness {score['date']:.0%}.")
        with cols[2]:
            st.metric("Match score", f"{score['total']:.0%}")
            claim_form(conn, result)


def claim_form(conn, item: dict) -> None:
    with st.expander("This is mine / I found this"):
        st.write("Answer the reporter's verification question to reveal "
                 "their contact details. This protects the real owner.")
        if item.get("verification_question"):
            st.markdown(f"**Question:** {item['verification_question']}")
        with st.form(f"claim_{item['id']}"):
            name = st.text_input("Your name")
            answer = st.text_input("Your answer")
            message = st.text_area("Message (optional)")
            if st.form_submit_button("Verify and show contact"):
                if dbmod.verify_claim(conn, item["id"], answer, name, message):
                    st.success("Verified. You can now contact the reporter:")
                    st.write(f"**{item.get('contact_name') or 'Reporter'}** - "
                             f"{item.get('contact_info') or 'via campus office'}")
                else:
                    st.error("That answer does not match. The contact details "
                             "stay hidden - try again or visit the campus office.")


def item_card(conn, item: dict) -> None:
    st.markdown(
        f"<span class='badge badge-{item['report_type']}'>"
        f"{item['report_type'].upper()}</span> "
        f"<span class='muted'>{DISPLAY.get(item['category'], item['category'])}</span>",
        unsafe_allow_html=True)
    if item.get("image_path") and (ROOT / item["image_path"]).exists():
        st.image(str(ROOT / item["image_path"]), width="stretch")
    st.markdown(f"**{item['title']}**")
    st.markdown(f"<span class='muted'>{item['location']} · {item['item_date']}"
                f"{' · sample listing' if item.get('is_sample') else ''}</span>",
                unsafe_allow_html=True)
    if item.get("description"):
        st.write(item["description"])
    if item.get("predicted_category"):
        st.caption(f"CNN recognised: {DISPLAY.get(item['predicted_category'], '')} "
                   f"({min(item.get('prediction_confidence') or 0, 0.999):.1%} confidence)")
    claim_form(conn, item)


# ------------------------------------------------------------------ pages
def page_home(conn) -> None:
    stats = dbmod.stats(conn)
    cols = st.columns(4)
    cols[0].metric("Open lost reports", stats["open_lost"])
    cols[1].metric("Open found reports", stats["open_found"])
    cols[2].metric("Resolved", stats["resolved"])
    cols[3].metric("Item categories", len(CLASSES))

    st.subheader("How it works")
    steps = st.columns(3)
    steps[0].markdown("**1. Report**\n\nUpload a photo of the lost or found "
                      "item with where and when it happened.")
    steps[1].markdown("**2. AI matching**\n\nA CNN recognises the item and "
                      "KNN finds the most similar reports of the opposite type.")
    steps[2].markdown("**3. Safe handover**\n\nContact details are revealed "
                      "only after the claimant answers a verification question.")

    st.subheader("Latest reports")
    items = dbmod.list_items(conn)[:6]
    if not items:
        st.info("No reports yet. Be the first to report an item.")
    for row_start in range(0, len(items), 3):
        cols = st.columns(3)
        for col, item in zip(cols, items[row_start:row_start + 3]):
            with col:
                item_card(conn, item)


def page_report(conn, report_type: str) -> None:
    st.subheader(f"Report a {report_type} item")
    uploaded = st.file_uploader("Item photograph", type=["jpg", "jpeg", "png"],
                                key=f"upload_{report_type}")
    analysis = None
    image = None
    if uploaded is not None:
        image = Image.open(uploaded)
        st.image(image, width=320)
        analysis = analyse_image(image)
        st.success(f"CNN recognised this as **{DISPLAY[analysis['category']]}** "
                   f"({min(analysis['confidence'], 0.999):.1%} confidence). "
                   "You can correct the category below if needed.")
        st.caption("Other possibilities: " + ", ".join(
            f"{DISPLAY[c]} {p:.0%}" for c, p in analysis["top3"][1:]))

    default_idx = CLASSES.index(analysis["category"]) if analysis else 0
    with st.form(f"report_{report_type}"):
        title = st.text_input("Title", placeholder="e.g. Black leather wallet")
        category = st.selectbox("Category", CLASSES, index=default_idx,
                                format_func=lambda c: DISPLAY[c])
        description = st.text_area(
            "Description (colour, brand, distinguishing marks - "
            "do not write card numbers or other secrets)")
        location = st.selectbox("Location", LOCATIONS)
        item_date = st.date_input("Date", value=date.today())
        contact_name = st.text_input("Your name")
        contact_info = st.text_input("Contact (phone / email) - hidden until verified")
        question = st.text_input(
            "Verification question for the claimant",
            placeholder="e.g. What colour is the keychain attached to it?")
        answer = st.text_input("Correct answer (stored only as a hash)")
        submitted = st.form_submit_button(f"Submit {report_type} report")

    if submitted:
        if image is None:
            st.error("Please upload a photograph - the AI matching needs it.")
            return
        if not title.strip():
            st.error("Please give the item a title.")
            return
        item = {
            "report_type": report_type, "title": title.strip(),
            "category": category, "description": description.strip(),
            "location": location, "item_date": item_date.isoformat(),
            "image_path": save_upload(image),
            "predicted_category": analysis["category"],
            "prediction_confidence": analysis["confidence"],
            "contact_name": contact_name.strip(),
            "contact_info": contact_info.strip(),
            "verification_question": question.strip(),
            "verification_answer": answer.strip(),
        }
        item_id = dbmod.add_item(conn, item, embedding=analysis["embedding"])
        st.success(f"Report #{item_id} saved. Searching for matches...")
        opposite = "found" if report_type == "lost" else "lost"
        show_matches(item, analysis["embedding"], conn, opposite)


def page_match(conn) -> None:
    st.subheader("Find matches for a photograph")
    st.write("Upload a photo without creating a report - the CNN + KNN "
             "engine will rank the closest open reports.")
    looking_for = st.radio("I am looking for", ["found", "lost"], horizontal=True,
                           format_func=lambda v: f"an item that was {v}")
    uploaded = st.file_uploader("Item photograph", type=["jpg", "jpeg", "png"],
                                key="match_upload")
    if uploaded is None:
        return
    image = Image.open(uploaded)
    st.image(image, width=320)
    analysis = analyse_image(image)
    st.success(f"CNN recognised this as **{DISPLAY[analysis['category']]}** "
               f"({min(analysis['confidence'], 0.999):.1%} confidence).")
    location = st.selectbox("Location (optional, improves ranking)", [""] + LOCATIONS)
    query = {"category": analysis["category"], "location": location,
             "item_date": date.today().isoformat()}
    show_matches(query, analysis["embedding"], conn, looking_for)


def page_browse(conn) -> None:
    st.subheader("Browse and search reports")
    cols = st.columns(3)
    report_type = cols[0].selectbox("Type", ["All", "lost", "found"])
    category = cols[1].selectbox("Category", ["All"] + CLASSES,
                                 format_func=lambda c: DISPLAY.get(c, c))
    search = cols[2].text_input("Search title, description or location")
    items = dbmod.list_items(
        conn,
        report_type=None if report_type == "All" else report_type,
        category=category, search=search.strip())
    st.caption(f"{len(items)} open report(s)")
    for row_start in range(0, len(items), 3):
        cols = st.columns(3)
        for col, item in zip(cols, items[row_start:row_start + 3]):
            with col:
                item_card(conn, item)


def page_model() -> None:
    st.subheader("Model and evaluation")
    st.write(
        "The AI core uses only the two permitted algorithms for this "
        "project: a **convolutional neural network** (4 convolutional "
        "blocks, global average pooling, 128-unit embedding layer, "
        "softmax classifier - about 260k parameters) trained from scratch, "
        "and **K-nearest neighbours** over the CNN embeddings for "
        "similarity retrieval. No ready-made AI service is used.")
    if not METRICS_PATH.exists():
        st.info("Metrics file not found - run `python src/train.py` first.")
        return
    metrics = json.loads(METRICS_PATH.read_text())
    cols = st.columns(4)
    cols[0].metric("Test accuracy", f"{metrics['accuracy']:.1%}")
    cols[1].metric("Macro F1", f"{metrics['macro_f1']:.1%}")
    cols[2].metric("Retrieval Recall@1", f"{metrics['retrieval']['recall_at_1']:.1%}")
    cols[3].metric("Retrieval Recall@5", f"{metrics['retrieval']['recall_at_5']:.1%}")
    st.caption(
        f"Evaluated on {metrics['test_images']} unseen test images "
        f"(train {metrics['dataset_sizes']['train']} / "
        f"validation {metrics['dataset_sizes']['val']} / "
        f"test {metrics['dataset_sizes']['test']}, split by source photograph "
        "so no image leaks between splits).")
    cols = st.columns(2)
    if (ROOT / "model" / "confusion_matrix.png").exists():
        cols[0].image(str(ROOT / "model" / "confusion_matrix.png"),
                      caption="Confusion matrix on the test set")
    if (ROOT / "model" / "training_curves.png").exists():
        cols[1].image(str(ROOT / "model" / "training_curves.png"),
                      caption="Training loss and accuracy")
    st.subheader("Per-category results")
    st.dataframe(
        [{"Category": DISPLAY[c], "Precision": round(v["precision"], 3),
          "Recall": round(v["recall"], 3), "F1": round(v["f1"], 3),
          "Test images": v["support"]}
         for c, v in metrics["per_class"].items()],
        width="stretch", hide_index=True)
    st.subheader("Known limitations")
    st.write(
        "- The CNN recognises 10 common categories; unusual items fall back "
        "to the closest category, so the reporter can always correct it.\n"
        "- Similarity is visual, not proof of ownership - the verification "
        "question and a physical check complete the handover.\n"
        "- Training photographs come from public datasets, so very dark or "
        "blurry campus photos may match less reliably.")


def main() -> None:
    st.markdown(
        "<div class='hero'><h1>Lost &amp; Found AI</h1>"
        "<p>Report a lost or found item - a CNN recognises it and KNN "
        "matching reconnects it with its owner.</p></div>",
        unsafe_allow_html=True)
    conn = get_conn()
    page = st.sidebar.radio(
        "Menu",
        ["Home", "Report Lost Item", "Report Found Item",
         "Find Matches", "Browse Reports", "Model & Evaluation"])
    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Artificial Intelligence CCA Project\n\n"
        "Wasif Ali (245187) · Haseeb Shah (245391)\n\n"
        "Instructor: Mustajab Hussain\n\n"
        "Air University, Kamra Campus")
    if page == "Home":
        page_home(conn)
    elif page == "Report Lost Item":
        page_report(conn, "lost")
    elif page == "Report Found Item":
        page_report(conn, "found")
    elif page == "Find Matches":
        page_match(conn)
    elif page == "Browse Reports":
        page_browse(conn)
    else:
        page_model()


if __name__ == "__main__":
    main()
