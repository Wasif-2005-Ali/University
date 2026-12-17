"""Lost & Found AI - Streamlit application.

Run with:  streamlit run app.py

A CNN (src/cnn.py) recognises the item category and produces an image
embedding; KNN over those embeddings (src/matching.py) retrieves the most
similar reports of the opposite type.  Contact details stay hidden until
a claimant answers the reporter's verification question.

UI: a small design system (palette, typography, cards, badges, score bars)
is defined in CSS below so every page shares one professional look instead
of the default Streamlit styling.
"""
from __future__ import annotations

import base64
import io
import hashlib
import hmac
import html
import os
import random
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
from matching import WEIGHTS, rank_matches  # noqa: E402

DATA_DIR = ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "lost_found.db"
MODEL_PATH = ROOT / "model" / "lost_found_cnn.npz"
METRICS_PATH = ROOT / "model" / "metrics.json"

DISPLAY = {c: c.replace("_", " ").title() for c in CLASSES}
LOCATIONS = ["Main Library", "CS Block", "Cafeteria", "Auditorium",
             "Sports Complex", "Parking Area", "Admin Block",
             "Lecture Hall 3", "Hostel Gate", "Other"]

# Normal students get a simple menu. Browse Reports and Model & Evaluation
# are office/technical pages, so they live in the admin menu only.
PAGES = [
    ("Home", ":material/home:"),
    ("Report Lost Item", ":material/search:"),
    ("Report Found Item", ":material/inventory_2:"),
    ("Find Matches", ":material/auto_awesome:"),
]
ADMIN_PAGES = [
    ("Admin Panel", ":material/admin_panel_settings:"),
    ("Browse Reports", ":material/grid_view:"),
    ("Model & Evaluation", ":material/analytics:"),
]

st.set_page_config(page_title="Lost & Found AI",
                   page_icon=":material/search:",
                   layout="wide",
                   initial_sidebar_state="auto")

# ------------------------------------------------------------------ design
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root{
  --ink:#0f2233; --muted:#5b7186; --line:#e2eaf1;
  --navy:#0b3b4f; --teal:#0f766e; --teal-dark:#0b5e57;
  --lost-bg:#fdecec; --lost-ink:#b42318;
  --found-bg:#e6f6ec; --found-ink:#067647;
  --amber:#b54708; --amber-bg:#fffaeb;
  --card:#ffffff; --shadow:0 1px 2px rgba(11,59,79,.05),0 8px 24px -12px rgba(11,59,79,.18);
}
html,body,[class*="css"]{font-family:'Inter',-apple-system,'Segoe UI',sans-serif;}
.stApp{background:linear-gradient(180deg,#eef4f7 0,#f7fafc 340px,#f7fafc 100%);}
header[data-testid="stHeader"]{background:transparent;}
[data-testid="stToolbar"]{display:none;}
.stButton>button[kind="primary"],.stFormSubmitButton>button[kind="primary"]{color:#fff!important;}
.stButton>button[kind="primary"] *,.stFormSubmitButton>button[kind="primary"] *{color:#fff!important;}
.stFormSubmitButton>button{background:linear-gradient(90deg,#0f766e,#0d9488)!important;color:#fff!important;border:none!important;}
.stFormSubmitButton>button *{color:#fff!important;}
.block-container{max-width:1220px;padding:1.4rem 2rem 3rem;}
h1,h2,h3{color:var(--ink);letter-spacing:-.02em;}
p,li{color:#243b4d;}

/* ---------- sidebar ---------- */
/* Sidebar is the only navigation, so it must never collapse away:
   hide the collapse/expand controls and pin the sidebar open. */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"]{display:none!important;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#0a3247,#0b3b4f 55%,#0d4a43);
  border-right:none;min-width:290px;max-width:290px;
  transform:none!important;visibility:visible!important;margin-left:0!important;}
section[data-testid="stSidebar"] *{color:#e8f2f5;}
section[data-testid="stSidebar"] .block-container{padding:.65rem 1.1rem .65rem;}
.brand{display:flex;gap:.75rem;align-items:center;padding:.2rem .2rem 1.1rem;
  border-bottom:1px solid rgba(255,255,255,.14);margin-bottom:1rem;}
.brand-mark{width:46px;height:46px;border-radius:13px;flex:0 0 46px;
  background:linear-gradient(135deg,#14b8a6,#0ea5b7);display:flex;
  align-items:center;justify-content:center;box-shadow:0 8px 18px -6px rgba(20,184,166,.7);}
.brand-name{font-size:1.12rem;font-weight:800;line-height:1.15;color:#fff;}
.brand-sub{font-size:.76rem;color:#a9c6d2;margin-top:.15rem;}
.nav-label{font-size:.7rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;
  color:#8fb3c2;margin:.4rem .35rem .45rem;}
section[data-testid="stSidebar"] .stButton>button{width:100%;display:flex;
  justify-content:flex-start;text-align:left;background:transparent;
  border:1px solid transparent;color:#dbeaf0;
  border-radius:11px;padding:.55rem .8rem;font-weight:600;font-size:.93rem;
  margin-bottom:.28rem;transition:all .15s ease;}
section[data-testid="stSidebar"] .stButton>button:hover{background:rgba(255,255,255,.09);
  border-color:rgba(255,255,255,.12);color:#fff;}
section[data-testid="stSidebar"] .stButton>button>div{width:100%;display:flex;
  justify-content:flex-start!important;align-items:center;gap:.55rem;}
div[data-testid="stSegmentedControl"] button[aria-checked="true"],
div[data-testid="stButtonGroup"] button[aria-checked="true"],
div[data-baseweb="button-group"] button[aria-checked="true"]{
  background:#0f766e!important;color:#fff!important;border-color:#0f766e!important;}
div[data-testid="stSegmentedControl"] button,
div[data-testid="stButtonGroup"] button{border-radius:10px!important;font-weight:650;}
input:focus,textarea:focus{border-color:#0f766e!important;
  box-shadow:0 0 0 1px #0f766e!important;}
section[data-testid="stSidebar"] .stButton>button[kind="primary"]{
  background:linear-gradient(90deg,#0f766e,#0d9488);color:#fff;border-color:transparent;
  box-shadow:0 8px 18px -8px rgba(13,148,136,.9);}
.side-card{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.13);
  border-radius:14px;padding:.95rem 1rem;margin-top:1.1rem;font-size:.83rem;line-height:1.55;}
.side-card b{color:#fff;}
.side-card .dim{color:#a9c6d2;}
.side-stats{display:flex;gap:.5rem;margin-top:.7rem;}
.side-stat{flex:1;background:rgba(255,255,255,.08);border-radius:10px;
  padding:.5rem .4rem;text-align:center;}
.side-stat .n{font-size:1.15rem;font-weight:800;color:#fff;line-height:1;}
.side-stat .t{font-size:.66rem;color:#a9c6d2;text-transform:uppercase;letter-spacing:.06em;}

/* ---------- welcome screen ---------- */
.welcome{max-width:860px;margin:3.2rem auto 0;text-align:center;}
.welcome .hero{margin-bottom:1.6rem;}
.welcome h1{color:#fff;font-size:2.7rem;line-height:1.12;margin:.8rem 0;}
.welcome .hero p{color:#d7e9ef;font-size:1.05rem;line-height:1.65;}
.welcome-card{background:#fff;border:1px solid var(--line);border-radius:18px;
  padding:1.6rem 1.8rem;box-shadow:var(--shadow);text-align:left;height:100%;}
.welcome-card h3{margin:.2rem 0 .5rem;}
.welcome-card p{color:var(--muted);line-height:1.6;font-size:.94rem;}
.admin-badge{display:inline-block;background:#fffaeb;color:#b54708!important;border:1px solid #fedf89;
  border-radius:999px;padding:.18rem .65rem;font-size:.74rem;font-weight:750;}

/* ---------- hero & page headers ---------- */
.hero{position:relative;overflow:hidden;border-radius:22px;color:#fff;
  background:linear-gradient(118deg,#083247 0%,#0b4a5e 45%,#0f766e 100%);
  padding:2.4rem 2.6rem 2.2rem;margin-bottom:1.4rem;
  box-shadow:0 24px 44px -20px rgba(8,50,71,.55);}
.hero::after{content:"";position:absolute;right:-90px;top:-120px;width:360px;height:360px;
  border-radius:50%;background:radial-gradient(circle,rgba(45,212,191,.35),transparent 65%);}
.hero::before{content:"";position:absolute;right:150px;bottom:-170px;width:300px;height:300px;
  border-radius:50%;border:46px solid rgba(255,255,255,.05);}
.eyebrow{display:inline-flex;align-items:center;gap:.45rem;background:rgba(255,255,255,.13);
  border:1px solid rgba(255,255,255,.22);color:#cffafe;font-size:.74rem;font-weight:700;
  letter-spacing:.1em;text-transform:uppercase;padding:.32rem .75rem;border-radius:999px;}
.hero h1{color:#fff;font-size:2.65rem;font-weight:800;margin:.85rem 0 .5rem;line-height:1.08;}
.hero h1 .accent{color:#5eead4;}
.hero p{color:#d7e9ef;font-size:1.04rem;line-height:1.6;max-width:640px;margin:0;}
.hero-chips{display:flex;gap:.5rem;flex-wrap:wrap;margin-top:1.15rem;position:relative;z-index:1;}
.hero-chip{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);
  color:#e6f4f7;font-size:.8rem;font-weight:600;padding:.34rem .7rem;border-radius:999px;}
.page-head{margin:.2rem 0 1.25rem;}
.page-head .eyebrow{background:#e6f4f1;border-color:#c8e6df;color:var(--teal-dark);}
.page-head h1{font-size:2rem;font-weight:800;margin:.65rem 0 .3rem;}
.page-head p{color:var(--muted);font-size:.99rem;margin:0;max-width:720px;line-height:1.55;}
.section-title{font-size:1.28rem;font-weight:800;color:var(--ink);margin:1.7rem 0 .35rem;}
.section-sub{color:var(--muted);font-size:.92rem;margin:0 0 1rem;}

/* ---------- cards, stats, badges ---------- */
div[data-testid="stVerticalBlockBorderWrapper"]{background:var(--card);
  border:1px solid var(--line)!important;border-radius:18px!important;
  box-shadow:var(--shadow);}
.stat-card{background:var(--card);border:1px solid var(--line);border-radius:18px;
  padding:1.15rem 1.25rem;box-shadow:var(--shadow);height:100%;}
.stat-card .icon{width:40px;height:40px;border-radius:12px;display:flex;align-items:center;
  justify-content:center;font-size:1.15rem;margin-bottom:.7rem;}
.stat-card .num{font-size:2rem;font-weight:800;color:var(--ink);line-height:1;}
.stat-card .lbl{color:var(--muted);font-size:.86rem;font-weight:600;margin-top:.3rem;}
.step-card{background:var(--card);border:1px solid var(--line);border-radius:18px;
  padding:1.35rem 1.4rem;box-shadow:var(--shadow);height:100%;}
.step-num{width:38px;height:38px;border-radius:50%;font-weight:800;color:#fff;
  display:flex;align-items:center;justify-content:center;margin-bottom:.85rem;
  background:linear-gradient(135deg,#0f766e,#0ea5b7);box-shadow:0 8px 16px -7px rgba(15,118,110,.8);}
.step-card h3{margin:0 0 .4rem;font-size:1.05rem;}
.step-card p{color:var(--muted);font-size:.92rem;line-height:1.6;margin:0;}
.badge{display:inline-flex;align-items:center;gap:.3rem;padding:.24rem .65rem;
  border-radius:999px;font-size:.72rem;font-weight:700;letter-spacing:.04em;
  text-transform:uppercase;white-space:nowrap;}
.badge-lost{background:var(--lost-bg);color:var(--lost-ink);}
.badge-found{background:var(--found-bg);color:var(--found-ink);}
.badge-cat{background:#eef4f8;color:#33566e;text-transform:none;letter-spacing:0;font-size:.78rem;}
.badge-high{background:#0f766e;color:#fff;}
.badge-medium{background:#f79009;color:#fff;}
.badge-low{background:#98a2b3;color:#fff;}
.item-img{width:100%!important;height:205px!important;object-fit:cover!important;border-radius:13px;display:block;
  background:#e8eff4;}
.item-title{font-size:1.06rem;font-weight:750;color:var(--ink);margin:.75rem 0 .25rem;
  line-height:1.3;}
.item-meta{color:var(--muted);font-size:.85rem;display:flex;flex-wrap:wrap;gap:.25rem .8rem;}
.item-desc{color:#3d5569;font-size:.9rem;line-height:1.55;margin:.55rem 0 0;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}
.conf-row{display:flex;align-items:center;gap:.55rem;margin-top:.75rem;font-size:.8rem;
  color:var(--muted);}
.bar-track{flex:1;height:7px;border-radius:99px;background:#e6eef3;overflow:hidden;}
.bar-fill{height:100%;border-radius:99px;background:linear-gradient(90deg,#0f766e,#14b8a6);}
.chip-row{display:flex;flex-wrap:wrap;gap:.45rem;margin:.2rem 0 .4rem;}
.cat-chip{background:#fff;border:1px solid var(--line);color:#33566e;border-radius:999px;
  padding:.38rem .8rem;font-size:.84rem;font-weight:600;box-shadow:var(--shadow);}

/* ---------- match results ---------- */
.match-img{width:100%!important;height:190px!important;object-fit:cover!important;border-radius:13px;display:block;
  background:#e8eff4;}
.score-big{font-size:2.5rem;font-weight:800;line-height:1;color:var(--ink);}
.score-lbl{color:var(--muted);font-size:.78rem;font-weight:700;text-transform:uppercase;
  letter-spacing:.08em;}
.breakdown{margin-top:.8rem;display:grid;gap:.5rem;}
.break-row{display:grid;grid-template-columns:118px 1fr 44px;align-items:center;
  gap:.6rem;font-size:.82rem;color:#3d5569;}
.break-row .val{text-align:right;font-weight:700;color:var(--ink);}
.rank-badge{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;
  border-radius:9px;background:var(--navy);color:#fff;font-weight:800;font-size:.9rem;}

/* ---------- forms & widgets ---------- */
.stButton>button{border-radius:11px;font-weight:650;padding:.55rem 1.15rem;}
.stButton>button[kind="primary"],.stFormSubmitButton>button{
  background:linear-gradient(90deg,#0f766e,#0d9488);border:none;color:#fff;
  box-shadow:0 10px 20px -10px rgba(15,118,110,.85);}
.stButton>button[kind="primary"]:hover,.stFormSubmitButton>button:hover{
  background:linear-gradient(90deg,#0b5e57,#0f766e);color:#fff;}
.stFormSubmitButton>button{width:100%;padding:.7rem 1rem;font-size:.98rem;border-radius:12px;}
div[data-testid="stFileUploader"] section{border:1.6px dashed #b9cfdb;border-radius:16px;
  background:#f2f8fa;padding:1.1rem;}
div[data-testid="stFileUploader"] section:hover{border-color:#0f766e;background:#ecf7f4;}
label[data-testid="stWidgetLabel"] p{font-weight:650;color:var(--ink);font-size:.9rem;}
input,textarea,div[data-baseweb="select"]>div{border-radius:11px!important;}
div[data-testid="stExpander"]{border:1px solid var(--line);border-radius:14px;
  background:#fbfdff;margin-top:.8rem;}
div[data-testid="stExpander"] summary{font-weight:650;color:var(--navy);}
div[data-testid="stAlert"]{border-radius:14px;}
.empty-state{border:1.6px dashed #c3d5df;border-radius:18px;background:#fbfdff;
  padding:2.4rem 2rem;text-align:center;color:var(--muted);}
.empty-state .big{font-size:2.1rem;margin-bottom:.5rem;}
.empty-state h3{margin:.2rem 0 .35rem;color:var(--ink);}
.ai-result{background:linear-gradient(120deg,#ecfdf5,#f0fdfa);border:1px solid #a7e8d5;
  border-radius:16px;padding:1.05rem 1.2rem;margin:.9rem 0;}
.ai-result .cat{font-size:1.3rem;font-weight:800;color:#065f46;}
.ai-result .sub{color:#3f6f63;font-size:.86rem;margin-top:.15rem;}
.preview-img{width:100%!important;height:250px!important;object-fit:cover!important;border-radius:15px;display:block;
  border:1px solid var(--line);}
.form-section{font-size:.78rem;font-weight:800;letter-spacing:.1em;text-transform:uppercase;
  color:var(--teal-dark);margin:1.15rem 0 .55rem;padding-bottom:.4rem;
  border-bottom:1px solid var(--line);}
.form-section:first-child{margin-top:0;}
.privacy-note{background:var(--amber-bg);border:1px solid #fedf89;border-radius:13px;
  padding:.8rem 1rem;font-size:.87rem;color:#7a3a06;line-height:1.55;margin:.6rem 0;}
.success-card{background:linear-gradient(120deg,#ecfdf5,#f0fdfa);border:1px solid #6ee7b7;
  border-radius:16px;padding:1.1rem 1.3rem;margin:1rem 0;}
.success-card h3{margin:0 0 .3rem;color:#065f46;}
.success-card p{margin:0;color:#3f6f63;font-size:.93rem;}
.footer{margin-top:3rem;padding-top:1.2rem;border-top:1px solid var(--line);
  display:flex;justify-content:space-between;flex-wrap:wrap;gap:.5rem;
  color:#8496a8;font-size:.83rem;}

/* ---------- professional polish v2 ---------- */
.stApp{background:
  radial-gradient(900px 420px at 85% -80px, rgba(20,184,166,.14), transparent 60%),
  radial-gradient(700px 380px at -120px 120px, rgba(11,74,94,.10), transparent 60%),
  linear-gradient(180deg,#eef4f7 0,#f7fafc 360px,#f7fafc 100%);}
header[data-testid="stHeader"]{height:0;}
[data-testid="stDecoration"],[data-testid="stStatusWidget"]{display:none;}
.block-container{max-width:min(1520px,96vw);padding:1.6rem 2.2rem 3.2rem;}
div[data-testid="stVerticalBlock"]{gap:.9rem;}
section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"]{gap:.18rem;}
section[data-testid="stSidebar"] div[data-testid="stElementContainer"]{margin-bottom:0!important;}
section[data-testid="stSidebar"] .stButton>button{padding:.62rem .85rem;margin-bottom:.12rem;
  font-size:.94rem;border-radius:12px;}
section[data-testid="stSidebar"] .stButton>button:hover{transform:translateX(2px);}
.brand{padding-bottom:1.25rem;}
.side-card{border-radius:16px;}
.hero{border-radius:26px;padding:2.7rem 3rem 2.5rem;
  background:linear-gradient(118deg,#062c3f 0%,#0a465e 48%,#0f766e 105%);}
.hero h1{font-size:2.9rem;letter-spacing:-.03em;}
.hero p{font-size:1.05rem;line-height:1.7;}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:20px!important;
  padding:.35rem .55rem;transition:box-shadow .18s ease,transform .18s ease;}
div[data-testid="stVerticalBlockBorderWrapper"]:hover{
  box-shadow:0 18px 36px -20px rgba(11,59,79,.35);}
.stat-card,.step-card{border-radius:20px;padding:1.35rem 1.45rem;}
.stat-card{position:relative;overflow:hidden;}
.stat-card::before{content:"";position:absolute;left:0;top:0;right:0;height:4px;
  background:linear-gradient(90deg,#0f766e,#2dd4bf);}
.stat-card .num{font-size:2.25rem;letter-spacing:-.03em;}
.step-card p{line-height:1.7;}
.stButton>button{border-radius:13px;padding:.68rem 1.25rem;font-weight:700;
  transition:transform .15s ease,box-shadow .15s ease,background .15s ease;}
.stButton>button:hover{transform:translateY(-1px);}
.stButton>button:not([kind="primary"]){background:#fff;border:1px solid #cfdde7;color:var(--navy);
  box-shadow:0 6px 16px -12px rgba(11,59,79,.45);}
.stButton>button:not([kind="primary"]):hover{border-color:#0f766e;color:#0b5e57;background:#f2fbf9;}
input,textarea,div[data-baseweb="select"]>div{background:#fff!important;
  border:1px solid #cfdde7!important;min-height:46px;}
textarea{min-height:96px;}
input::placeholder,textarea::placeholder{color:#93a7b8!important;}
label[data-testid="stWidgetLabel"] p{font-size:.9rem;margin-bottom:.1rem;}
div[data-testid="stExpander"]{border-radius:16px;background:#fff;overflow:hidden;}
div[data-testid="stExpander"] summary{padding:.35rem .2rem;}
div[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);
  border-radius:18px;padding:1rem 1.2rem;box-shadow:var(--shadow);}
.item-img,.match-img{border-radius:16px;}
.empty-state{border-radius:22px;background:linear-gradient(180deg,#ffffff,#f4faf9);
  padding:3rem 2rem;}
.form-section{margin-top:1.5rem;}
::-webkit-scrollbar{width:10px;height:10px;}
::-webkit-scrollbar-thumb{background:#b9cfdb;border-radius:99px;border:2px solid #eef4f7;}
::-webkit-scrollbar-track{background:transparent;}





/* remove Streamlit sidebar header spacer + excess bottom padding */
div[data-testid="stSidebarHeader"]{display:none!important;height:0!important;}
div[data-testid="stSidebarUserContent"]{padding:.7rem .9rem .7rem!important;}

/* sidebar tagline/menu polish */
.brand-sub{font-size:.82rem;line-height:1.45;}
.brand-name{white-space:nowrap;}
.nav-label{margin:.3rem .35rem 1.4rem;}
section[data-testid="stSidebar"] .stButton button{font-size:.95rem;}


/* ---------- welcome v3: full-screen split landing ---------- */
.wl-brand{display:flex;align-items:center;gap:.85rem;margin-bottom:2.6rem;}
.wl-brand .mark{width:52px;height:52px;border-radius:16px;flex:0 0 52px;
  background:linear-gradient(135deg,#2dd4bf,#0ea5b7);display:flex;align-items:center;
  justify-content:center;font-size:1.45rem;box-shadow:0 16px 32px -12px rgba(45,212,191,.75);}
.wl-brand .name{color:#fff;font-size:1.08rem;font-weight:800;line-height:1.2;}
.wl-brand .sub{color:#9fc9d4;font-size:.83rem;margin-top:.15rem;}
.wl-eyebrow{display:inline-block;color:#5eead4;border:1px solid rgba(94,234,212,.4);
  background:rgba(45,212,191,.1);border-radius:999px;padding:.34rem .85rem;
  font-size:.72rem;font-weight:800;letter-spacing:.14em;text-transform:uppercase;}
.wl-h1{color:#fff;font-size:clamp(2.5rem,4.2vw,4.6rem);line-height:1.04;letter-spacing:-.04em;
  font-weight:850;margin:1.15rem 0 1rem;}
.wl-h1 .accent{color:#2dd4bf;}
.wl-p{color:#c9e2ea;font-size:clamp(1rem,1.15vw,1.22rem);line-height:1.75;max-width:640px;margin:0;}
.wl-feats{margin:1.7rem 0 0;display:grid;gap:.8rem;}
.wl-feat{display:flex;gap:.8rem;align-items:flex-start;color:#e6f4f7;font-size:clamp(.94rem,1.05vw,1.08rem);line-height:1.55;}
.wl-feat .tick{width:26px;height:26px;border-radius:50%;flex:0 0 26px;
  background:rgba(45,212,191,.16);border:1px solid rgba(94,234,212,.45);
  color:#5eead4;display:flex;align-items:center;justify-content:center;
  font-size:.8rem;font-weight:900;margin-top:.05rem;}
.wl-feat b{color:#fff;}
.wl-stats{display:flex;gap:clamp(1.6rem,3.5vw,3.6rem);margin-top:2.3rem;padding-top:1.5rem;
  border-top:1px solid rgba(255,255,255,.14);flex-wrap:wrap;}
.wl-stat .n{color:#fff;font-size:clamp(1.7rem,2.2vw,2.5rem);font-weight:850;line-height:1;letter-spacing:-.02em;}
.wl-stat .t{color:#9fc9d4;font-size:.74rem;font-weight:700;text-transform:uppercase;
  letter-spacing:.09em;margin-top:.4rem;}
.wl-foot{color:#7fa8b8;font-size:.82rem;line-height:1.7;margin-top:2rem;}
/* The entry panel is a white card on the dark welcome background, so its
   text colours are pinned explicitly: without this, Streamlit's own
   heading/label colours (or a theme change) can leave dark text on the
   dark page if the card background ever fails to apply. */
.wl-panel-head h2{font-size:1.65rem;letter-spacing:-.025em;margin:.1rem 0 .35rem;
  color:var(--ink)!important;}
.wl-panel-head p{color:#43596b!important;line-height:1.65;margin:0 0 1.2rem;font-size:.96rem;}
.wl-divider{display:flex;align-items:center;gap:.9rem;color:#5b7186!important;font-size:.78rem;
  font-weight:700;letter-spacing:.1em;text-transform:uppercase;margin:1.35rem 0 1rem;}
.wl-divider::before,.wl-divider::after{content:"";flex:1;height:1px;background:#cfdde7;}
.wl-admin-note{color:#43596b!important;font-size:.87rem;line-height:1.6;margin:.2rem 0 .8rem;}
@media (max-width:900px){.wl-h1{font-size:2.7rem;}.wl-brand{margin-bottom:1.6rem;}}

/* ---------- clean UI v3 ---------- */
section[data-testid="stSidebar"]{min-width:272px;max-width:272px;}
.hero{padding:2.25rem 2.6rem 2.05rem;border-radius:24px;}
.hero h1{font-size:clamp(2.1rem,3.4vw,3.4rem);}
.page-head h1{font-size:1.85rem;}
.section-title{font-size:1.2rem;margin-top:1.45rem;}
.stat-card,.step-card{padding:1.2rem 1.3rem;}
div[data-testid="stVerticalBlock"]{gap:.75rem;}

/* ---------- welcome v2: split premium panel ---------- */
.welcome-wrap{max-width:1040px;margin:2.2rem auto 0;}
.welcome-hero{position:relative;overflow:hidden;border-radius:30px;color:#fff;
  background:linear-gradient(122deg,#052a3d 0%,#0a465e 46%,#0f766e 108%);
  padding:3.1rem 3.4rem 2.7rem;box-shadow:0 34px 64px -28px rgba(6,42,61,.65);
  margin-bottom:1.35rem;}
.welcome-hero::after{content:"";position:absolute;right:-110px;top:-150px;width:420px;height:420px;
  border-radius:50%;background:radial-gradient(circle,rgba(45,212,191,.42),transparent 65%);}
.welcome-hero::before{content:"";position:absolute;right:190px;bottom:-210px;width:340px;height:340px;
  border-radius:50%;border:52px solid rgba(255,255,255,.055);}
.welcome-logo{display:flex;align-items:center;gap:.9rem;position:relative;z-index:1;}
.welcome-logo .mark{width:56px;height:56px;border-radius:17px;flex:0 0 56px;
  background:linear-gradient(135deg,#2dd4bf,#0ea5b7);display:flex;align-items:center;
  justify-content:center;font-size:1.55rem;box-shadow:0 14px 28px -10px rgba(45,212,191,.8);}
.welcome-logo .name{font-size:1.05rem;font-weight:800;letter-spacing:.02em;}
.welcome-logo .sub{color:#a9d8dd;font-size:.82rem;margin-top:.1rem;}
.welcome-hero h1{color:#fff;font-size:3.35rem;line-height:1.05;letter-spacing:-.035em;
  margin:1.7rem 0 .8rem;position:relative;z-index:1;max-width:700px;}
.welcome-hero h1 .accent{color:#5eead4;}
.welcome-hero p{color:#d9edf1;font-size:1.08rem;line-height:1.75;max-width:680px;
  margin:0;position:relative;z-index:1;}
.welcome-stats{display:flex;gap:.8rem;flex-wrap:wrap;margin-top:1.7rem;position:relative;z-index:1;}
.welcome-stat{background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.16);
  border-radius:16px;padding:.85rem 1.15rem;min-width:128px;backdrop-filter:blur(6px);}
.welcome-stat .n{font-size:1.55rem;font-weight:800;line-height:1;color:#fff;}
.welcome-stat .t{color:#b7dbe2;font-size:.74rem;font-weight:700;text-transform:uppercase;
  letter-spacing:.08em;margin-top:.35rem;}
.welcome-card{border:none;box-shadow:none;padding:.7rem .8rem .4rem;min-height:0;background:transparent;}
.welcome-card .icon{width:52px;height:52px;border-radius:16px;display:flex;align-items:center;
  justify-content:center;font-size:1.45rem;margin-bottom:1rem;}
.welcome-card.guest .icon{background:#e6f6f1;}
.welcome-card.admin .icon{background:#fffaeb;}
.welcome-card h3{font-size:1.32rem;letter-spacing:-.02em;margin:0 0 .45rem;}
.welcome-card p{font-size:.96rem;line-height:1.7;margin:0;}
.welcome-foot{text-align:center;color:#71879a;font-size:.88rem;margin-top:1.5rem;line-height:1.7;}
@media (max-width:900px){
  .welcome-hero{padding:2.1rem 1.6rem;} .welcome-hero h1{font-size:2.35rem;}
  .welcome-card{min-height:0;} .block-container{padding:1rem 1rem 2.6rem;}
}

@media (max-width:900px){
  .hero{padding:1.7rem 1.4rem;} .hero h1{font-size:2rem;}
  .block-container{padding:1rem 1rem 2.5rem;}
}
/* ---------- mobile only (PC unchanged) ---------- */
@media (max-width:768px){
  .block-container{padding:.8rem .8rem 2.2rem!important;max-width:100vw;}
  section[data-testid="stSidebar"]{min-width:240px!important;max-width:240px!important;width:240px!important;}
  section[data-testid="stSidebar"] .stButton button{font-size:.9rem;padding:.55rem .7rem;}
  .brand-name{font-size:1rem;}
  .brand-sub{font-size:.76rem;}
  .hero{padding:1.25rem 1.1rem;border-radius:18px;}
  .hero h1{font-size:1.65rem;line-height:1.15;}
  .hero p{font-size:.92rem;line-height:1.55;}
  .page-head h1{font-size:1.45rem;}
  .page-head p{font-size:.92rem;}
  .section-title{font-size:1.05rem;margin-top:1.1rem;}
  .stat-card,.step-card{padding:.95rem 1rem;}
  .wl-brand{margin-bottom:1.1rem;}
  .wl-brand .mark{width:42px;height:42px;flex-basis:42px;border-radius:13px;font-size:1.15rem;}
  .wl-brand .name{font-size:.98rem;}
  .wl-brand .sub{font-size:.76rem;}
  .wl-eyebrow{font-size:.64rem;padding:.28rem .7rem;}
  .wl-h1{font-size:1.95rem;line-height:1.12;margin:.8rem 0 .7rem;}
  .wl-p{font-size:.94rem;line-height:1.6;}
  .wl-feats{margin-top:1.1rem;gap:.6rem;}
  .wl-feat{font-size:.88rem;line-height:1.5;}
  .wl-feat .tick{width:22px;height:22px;flex-basis:22px;font-size:.7rem;}
  .wl-stats{gap:1.2rem;margin-top:1.4rem;padding-top:1rem;}
  .wl-stat .n{font-size:1.45rem;}
  .wl-stat .t{font-size:.66rem;}
  .wl-foot{font-size:.76rem;margin-top:1.2rem;}
  .wl-panel-head h2{font-size:1.35rem;}
  .wl-panel-head p{font-size:.9rem;}
}

/* mobile drawer v2 */
@media (max-width:768px){
  section[data-testid="stSidebar"]{min-width:208px!important;max-width:208px!important;width:208px!important;}
  section[data-testid="stSidebar"] .block-container{padding:.55rem .65rem!important;}
  div[data-testid="stSidebarUserContent"]{padding:.55rem .65rem!important;}
  .brand-name{font-size:.92rem!important;white-space:normal!important;line-height:1.2;}
  .brand-sub{font-size:.72rem!important;line-height:1.35;}
  .nav-label{margin:.15rem .2rem .7rem!important;font-size:.68rem;}
  section[data-testid="stSidebar"] .stButton button{font-size:.86rem!important;padding:.5rem .6rem!important;}
  .brand{gap:.6rem!important;}
  .brand-mark{width:38px!important;height:38px!important;flex-basis:38px!important;border-radius:11px!important;}
  .side-card{padding:.75rem .8rem!important;margin-top:.7rem!important;font-size:.8rem!important;line-height:1.5!important;}
  .side-card b{font-size:.86rem!important;}
  .side-stats{gap:.4rem!important;}
  .side-stat{padding:.45rem .2rem!important;}
  .side-stat .n{font-size:1.1rem!important;}
  .side-stat .t{font-size:.58rem!important;}
  .hero h1{font-size:1.5rem;}
  .stat-card .num{font-size:1.5rem!important;}
}

/* mobile hamburger: sidebar closed, 3-line button opens it */
@media (max-width:768px){
  [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"]{
    display:flex!important;position:fixed!important;top:.55rem;left:.55rem;z-index:1000001;
    width:42px;height:42px;border-radius:12px;align-items:center;justify-content:center;
    background:#0b3b4f!important;color:#fff!important;
    box-shadow:0 8px 20px -6px rgba(6,42,61,.55);}
  [data-testid="stSidebarCollapsedControl"] svg,
  [data-testid="stExpandSidebarButton"] svg{color:#fff!important;fill:#fff!important;}
  [data-testid="stSidebarCollapseButton"]{display:flex!important;color:#fff!important;}
  .block-container{padding-top:3.4rem!important;}
}

/* mobile floating menu button, sidebar hidden until tapped */
@media (max-width:768px){
  [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"]{
    top:auto!important;left:auto!important;bottom:1.1rem!important;right:1.1rem!important;
    width:56px!important;height:56px!important;border-radius:50%!important;
    background:linear-gradient(135deg,#0f766e,#0ea5b7)!important;
    box-shadow:0 14px 30px -8px rgba(6,42,61,.6)!important;}
  [data-testid="stSidebarCollapsedControl"] svg,
  [data-testid="stExpandSidebarButton"] svg{display:none!important;}
  [data-testid="stSidebarCollapsedControl"]::after,
  [data-testid="stExpandSidebarButton"]::after{
    content:"☰";color:#fff;font-size:1.45rem;font-weight:800;line-height:1;}
  .block-container{padding-top:.8rem!important;}
}

/* mobile floating menu fix: the rules above pin the sidebar open and hide
   the toolbar that contains Streamlit's expand button, so on phones the
   sidebar covered the screen and no floating button ever appeared.
   Mobile only -- desktop keeps the pinned sidebar exactly as before. */
@media (max-width:768px){
  /* collapsed sidebar fully off screen, content gets the whole width */
  section[data-testid="stSidebar"][data-collapsed="true"]{display:none!important;}
  /* open sidebar floats over the content like a drawer */
  section[data-testid="stSidebar"][data-collapsed="false"]{
    position:fixed!important;top:0;left:0;height:100dvh;z-index:1000000;
    box-shadow:24px 0 48px -18px rgba(6,42,61,.55);}
  /* the expand button lives in the header/toolbar, which is hidden above;
     bring back only that button, as the round floating menu button */
  header[data-testid="stHeader"]{display:block!important;height:0!important;
    min-height:0!important;background:transparent!important;pointer-events:none;}
  [data-testid="stToolbar"]{display:block!important;background:transparent!important;}
  [data-testid="stToolbarActions"],[data-testid="stAppDeployButton"],
  [data-testid="stMainMenu"]{display:none!important;}
  [data-testid="stExpandSidebarButton"]{
    display:flex!important;position:fixed!important;top:auto!important;left:auto!important;
    bottom:1.1rem!important;right:1.1rem!important;width:56px!important;height:56px!important;
    min-width:56px!important;border-radius:50%!important;pointer-events:auto!important;
    align-items:center!important;justify-content:center!important;
    background:linear-gradient(135deg,#0f766e,#0ea5b7)!important;color:#fff!important;
    box-shadow:0 14px 30px -8px rgba(6,42,61,.6)!important;z-index:1000001!important;}
  [data-testid="stExpandSidebarButton"] *{display:none!important;}
  [data-testid="stExpandSidebarButton"]::after{
    content:"☰";color:#fff;font-size:1.45rem;font-weight:800;line-height:1;}
  /* close button inside the open drawer */
  div[data-testid="stSidebarHeader"]{display:flex!important;height:auto!important;
    justify-content:flex-end!important;padding:.35rem .35rem 0!important;}
  [data-testid="stSidebarCollapseButton"]{display:flex!important;color:#fff!important;
    width:38px;height:38px;border-radius:11px;align-items:center;justify-content:center;
    background:rgba(255,255,255,.12)!important;}
}

</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ helpers
def esc(text) -> str:
    return html.escape(str(text or ""))


@st.cache_data(show_spinner=False)
def image_data_uri(path_str: str) -> str:
    path = Path(path_str)
    if not path.exists():
        return ""
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def pil_data_uri(image: Image.Image) -> str:
    import io
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def bar(pct: float) -> str:
    pct = max(0.0, min(1.0, pct))
    return (f"<div class='bar-track'><div class='bar-fill' "
            f"style='width:{pct * 100:.0f}%'></div></div>")


def go_to(page: str) -> None:
    st.session_state["page"] = page


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"<div class='page-head'><span class='eyebrow'>{esc(eyebrow)}</span>"
        f"<h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>",
        unsafe_allow_html=True)


def empty_state(icon: str, title: str, text: str) -> None:
    st.markdown(
        f"<div class='empty-state'><div class='big'>{icon}</div>"
        f"<h3>{esc(title)}</h3><p>{esc(text)}</p></div>",
        unsafe_allow_html=True)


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


def ai_result_card(analysis: dict) -> None:
    conf = min(analysis["confidence"], 0.999)
    others = " &nbsp;·&nbsp; ".join(
        f"{esc(DISPLAY[c])} {p:.0%}" for c, p in analysis["top3"][1:])
    st.markdown(
        f"<div class='ai-result'>"
        f"<div class='sub'>CNN RECOGNISED THIS ITEM AS</div>"
        f"<div class='cat'>{esc(DISPLAY[analysis['category']])}</div>"
        f"<div class='conf-row'><span>Confidence</span>{bar(conf)}"
        f"<b>{conf:.1%}</b></div>"
        f"<div class='sub' style='margin-top:.55rem'>Other possibilities: {others}</div>"
        f"</div>",
        unsafe_allow_html=True)


# ------------------------------------------------------------------ data
@st.cache_resource(show_spinner=False)
def _connect_once(database_url: str):
    """One shared connection for the whole app process.

    Opening a fresh cloud-database connection (and re-running schema
    checks) on every click was what made navigation feel slow.
    """
    return dbmod.connect(DB_PATH, database_url=database_url or None)


def get_conn():
    DATA_DIR.mkdir(exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    database_url = ""
    try:
        database_url = str(st.secrets.get("DATABASE_URL", ""))
    except Exception:
        database_url = ""
    return _connect_once(database_url)


@st.cache_data(ttl=20, show_spinner=False)
def cached_stats() -> dict:
    return dbmod.stats(get_conn())


@st.cache_data(ttl=60, show_spinner=False)
def cached_categories(only_active: bool = True) -> list[dict]:
    return dbmod.list_categories(get_conn(), only_active=only_active)


@st.cache_data(ttl=60, show_spinner=False)
def cached_locations(only_active: bool = True) -> list[str]:
    return dbmod.list_locations(get_conn(), only_active=only_active)


def clear_caches() -> None:
    cached_stats.clear()
    cached_categories.clear()
    cached_locations.clear()


def category_options(conn) -> tuple[list[str], dict[str, str]]:
    """Active categories as slugs + grouped display labels."""
    cats = cached_categories()
    labels = {c["slug"]: (c["name"] if c["group_name"] in ("Categories", "Other")
                          else f"{c['group_name']} — {c['name']}") for c in cats}
    return [c["slug"] for c in cats], labels


def cat_name(slug: str) -> str:
    return DISPLAY.get(slug, slug.replace("_", " ").title())


def admin_password_ok(password: str) -> bool:
    expected = ""
    try:
        expected = str(st.secrets.get("ADMIN_PASSWORD", ""))
    except Exception:
        expected = ""
    expected = expected or os.environ.get("ADMIN_PASSWORD", "")
    if not expected:
        return False
    return hmac.compare_digest(
        hashlib.sha256(password.encode()).hexdigest(),
        hashlib.sha256(expected.encode()).hexdigest())


def save_upload(image: Image.Image) -> str:
    """Photo as a compressed base64 data URI, stored inside the database
    itself so it survives Streamlit restarts along with the report."""
    img = image.convert("RGB")
    img.thumbnail((800, 800))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


# ------------------------------------------------------------------ cards
def badges_html(item: dict) -> str:
    return (f"<span class='badge badge-{item['report_type']}'>"
            f"{'● Lost' if item['report_type'] == 'lost' else '● Found'}</span> "
            f"<span class='badge badge-cat'>"
            f"{esc(cat_name(item['category']))}</span>")


def meta_html(item: dict) -> str:
    return (f"<div class='item-meta'><span>📍 {esc(item.get('location') or '—')}</span>"
            f"<span>🗓 {esc(item.get('item_date') or '—')}</span>"
            f"<span>Report #{item['id']}</span></div>")


def confidence_html(item: dict) -> str:
    if not item.get("predicted_category"):
        return ""
    conf = min(item.get("prediction_confidence") or 0, 0.999)
    return (f"<div class='conf-row'><span>CNN: "
            f"{esc(cat_name(item['predicted_category']))}</span>"
            f"{bar(conf)}<b>{conf:.0%}</b></div>")


def queue_toast(message: str) -> None:
    st.session_state["pending_toast"] = message


@st.dialog("Item photo", width="large")
def photo_dialog(uri: str, title: str) -> None:
    st.markdown(f"<img src='{uri}' style='width:100%;border-radius:14px' "
                f"alt=''/>", unsafe_allow_html=True)
    st.caption(f"{title} — use the ✕ in the corner to close.")


def item_card(conn, item: dict) -> None:
    with st.container(border=True):
        uri = item.get("image_data") or (
            image_data_uri(str(ROOT / item["image_path"]))
            if item.get("image_path") else "")
        img = f"<img class='item-img' src='{uri}' alt=''/>" if uri else ""
        st.markdown(
            f"{img}<div style='margin-top:.8rem'>{badges_html(item)}</div>"
            f"<div class='item-title'>{esc(item['title'])}</div>"
            f"{meta_html(item)}"
            + (f"<p class='item-desc'>{esc(item['description'])}</p>"
               if item.get("description") else "")
            + confidence_html(item),
            unsafe_allow_html=True)
        if uri and st.button("🔍 View full photo",
                             key=f"view_photo_{item['id']}_{st.session_state.get('page','')}"):
            photo_dialog(uri, item["title"])
        if item.get("contact_public"):
            st.success(f"📞 Finder contact (public): "
                       f"{item.get('contact_name') or 'Finder'} · "
                       f"{item.get('contact_info') or ''}")
        claim_form(conn, item)
        manage_form(conn, item)
        admin_delete(conn, item)


def claim_form(conn, item: dict) -> None:
    found = item["report_type"] == "found"
    has_question = bool(item.get("verification_question"))
    label = ("This is mine — contact the finder" if found
             else "I found this — contact the owner")
    _ev = st.session_state.get(f"exp_ver_{item['id']}", 0)
    with st.expander(f"🤝 {label}", key=f"claim_exp_{item['id']}_{_ev}"):
        if st.session_state.get(f"claimed_{item['id']}"):
            st.success("You can now contact the reporter:")
            st.markdown(f"**{esc(item.get('contact_name') or 'Reporter')}** · "
                        f"{esc(item.get('contact_info') or 'via campus office')}")
            st.caption("Meet in a public place on campus for the handover.")
            return
        if found and has_question:
            st.caption("The finder kept one private detail to check the real "
                       "owner. Answer in your own words — close answers "
                       "like “dark black” for “black” are accepted.")
            st.markdown(f"**Finder's question:** "
                        f"{esc(item['verification_question'])}")
        elif found and item.get("contact_public"):
            st.caption("The finder made their contact public — it is "
                       "shown on the card above. You can also leave your "
                       "own contact here.")
        elif found:
            st.caption("Leave your name and contact, and the finder's "
                       "contact will be shown to you directly.")
        else:
            st.caption("Leave your name and contact, and the owner's "
                       "contact will be shown to you directly. No "
                       "verification question — the owner is waiting for "
                       "your call.")
        with st.form(f"claim_{item['id']}", clear_on_submit=True):
            name = st.text_input("Your name *", placeholder="e.g. Ali Raza")
            contact = st.text_input("Your phone or email *",
                                    placeholder="03xx-xxxxxxx")
            answer = ""
            if found and has_question:
                answer = st.text_input(
                    "Your answer *",
                    placeholder="e.g. dark black, kala, black leather…")
            message = st.text_area(
                "Message (optional)",
                placeholder="e.g. I can meet at the library desk at 2 pm.")
            submitted = st.form_submit_button(
                "Verify and show contact" if (found and has_question)
                else "Show contact")
        if submitted:
            if not name.strip() or not contact.strip():
                st.error("Please enter your name and phone/email so the "
                         "other person can reach you too.")
            elif found and has_question and not answer.strip():
                st.error("Please write your answer — close answers are fine.")
            elif dbmod.verify_claim(conn, item["id"], answer, name, message,
                                    claimant_contact=contact.strip()):
                st.session_state[f"claimed_{item['id']}"] = True
                st.rerun()
            else:
                st.warning(
                    "Your answer did not match the finder's private detail, "
                    "so the contact stays hidden for now. Your claim has "
                    "been saved — try again with another detail you "
                    "remember (colour, sticker, contents…), or ask the "
                    "admin/campus office for help with proof like an old "
                    "photo of the item.")


def manage_form(conn, item: dict) -> None:
    """Reporter can mark their own report reunited with its manage code."""
    _ev = st.session_state.get(f"exp_ver_{item['id']}", 0)
    with st.expander("✅ This is resolved — mark as reunited",
                     key=f"manage_exp_{item['id']}_{_ev}"):
        st.caption("Only the reporter can do this. Use the 6-digit code "
                   "shown when the report was submitted — or, if you forgot "
                   "the code, the phone/email you gave in the report.")
        with st.form(f"manage_{item['id']}", clear_on_submit=True):
            code = st.text_input("Manage code (if you remember it)",
                                 placeholder="6-digit code")
            contact = st.text_input(
                "Forgot the code? Your phone/email from the report",
                placeholder="e.g. 03001234567")
            submitted = st.form_submit_button("Mark as reunited")
        if submitted:
            if (dbmod.manage_code_ok(conn, item["id"], code.strip())
                    or dbmod.reporter_contact_ok(conn, item["id"], contact)):
                dbmod.mark_resolved(conn, item["id"])
                clear_caches()
                st.session_state[f"exp_ver_{item['id']}"] = \
                    st.session_state.get(f"exp_ver_{item['id']}", 0) + 1
                queue_toast("🎉 Marked as reunited!")
                st.rerun()
            else:
                st.error("Code/contact does not match this report. "
                         "Use the same phone/email you gave when reporting, "
                         "or ask the admin to close it.")


def admin_delete(conn, item: dict) -> None:
    """Admin can delete any report directly from its card."""
    if not st.session_state.get("is_admin"):
        return
    _ev = st.session_state.get(f"exp_ver_{item['id']}", 0)
    with st.expander("🛡️ Admin: delete this report",
                     key=f"adm_exp_{item['id']}_{_ev}"):
        st.caption("Admin only. This permanently deletes the report "
                   "and its claims.")
        confirm = st.checkbox("Yes, delete permanently",
                              key=f"adm_del_confirm_{item['id']}")
        if st.button("Delete report", key=f"adm_del_btn_{item['id']}",
                     disabled=not confirm):
            dbmod.delete_item(conn, item["id"])
            clear_caches()
            queue_toast("🗑️ Report deleted.")
            st.rerun()


def match_card(conn, rank: int, result: dict) -> None:
    score = result["score"]
    with st.container(border=True):
        cols = st.columns([1.05, 1.9, 1.05], gap="medium")
        with cols[0]:
            uri = result.get("image_data") or (
                image_data_uri(str(ROOT / result["image_path"]))
                if result.get("image_path") else "")
            if uri:
                st.markdown(f"<img class='match-img' src='{uri}' alt=''/>",
                            unsafe_allow_html=True)
                if st.button("🔍 Full photo",
                             key=f"view_match_{result['id']}"):
                    photo_dialog(uri, result["title"])
        with cols[1]:
            st.markdown(
                f"<span class='rank-badge'>#{rank}</span> &nbsp;{badges_html(result)}"
                f"<div class='item-title'>{esc(result['title'])}</div>"
                f"{meta_html(result)}"
                + (f"<p class='item-desc'>{esc(result['description'])}</p>"
                   if result.get("description") else ""),
                unsafe_allow_html=True)
            rows = [
                ("Image similarity", score["image"]),
                ("Same category", score["category"]),
                ("Same location", score["location"]),
                ("Date closeness", score["date"]),
            ]
            breakdown = "".join(
                f"<div class='break-row'><span>{label}</span>{bar(v)}"
                f"<span class='val'>{v:.0%}</span></div>"
                for label, v in rows)
            st.markdown(f"<div class='breakdown'>{breakdown}</div>",
                        unsafe_allow_html=True)
            st.caption("Score = image 65% + category 20% + location 10% + date 5% "
                       "— every match can be explained, nothing is a black box.")
        with cols[2]:
            st.markdown(
                f"<div class='score-lbl'>Match score</div>"
                f"<div class='score-big'>{score['total']:.0%}</div>"
                f"<div style='margin:.5rem 0 .2rem'>"
                f"<span class='badge badge-{result['band'].lower()}'>"
                f"{result['band']} match</span></div>",
                unsafe_allow_html=True)
        claim_form(conn, result)


def show_matches(query: dict, embedding: np.ndarray, conn, opposite: str) -> None:
    candidates = dbmod.list_items(conn, report_type=opposite)
    st.markdown(f"<div class='section-title'>Possible matches</div>"
                f"<p class='section-sub'>Ranked by the CNN + KNN engine "
                f"against open {opposite} reports, best first.</p>",
                unsafe_allow_html=True)
    if not candidates:
        empty_state("🔎", f"No open {opposite} reports to match against yet",
                    "Matching needs real reports on both sides. As soon as "
                    f"someone submits a {opposite} report, it will be "
                    "compared against this photograph automatically.")
        return
    results = rank_matches(query, embedding, candidates,
                           dbmod.embeddings_of(candidates), top_n=5)
    for rank, result in enumerate(results, start=1):
        match_card(conn, rank, result)


def report_grid(conn, items: list[dict]) -> None:
    for row_start in range(0, len(items), 3):
        cols = st.columns(3, gap="medium")
        for col, item in zip(cols, items[row_start:row_start + 3]):
            with col:
                item_card(conn, item)


# ------------------------------------------------------------------ pages
def page_home(conn) -> None:
    stats = cached_stats()
    st.markdown(
        "<div class='hero'><span class='eyebrow'>Air University · Kamra Campus</span>"
        "<h1>Lost something?<br/>Let <span class='accent'>AI</span> find its way back.</h1>"
        "<p>Report a lost or found item with a photograph. A convolutional "
        "neural network recognises it, K-nearest-neighbour matching ranks the "
        "closest reports, and a private identifying detail keeps the "
        "handover safe — so items return to their real owners.</p>"
        "<div class='hero-chips'><span class='hero-chip'>🧠 CNN image recognition</span>"
        "<span class='hero-chip'>🎯 Explainable match scores</span>"
        "<span class='hero-chip'>🔐 Privacy-safe handover</span></div></div>",
        unsafe_allow_html=True)

    cta = st.columns([1, 1, 1, 1.6], gap="medium")
    cta[0].button("I lost an item", icon=":material/search:", type="primary",
                  width="stretch", on_click=go_to, args=("Report Lost Item",))
    cta[1].button("I found an item", icon=":material/inventory_2:",
                  width="stretch", on_click=go_to, args=("Report Found Item",))
    cta[2].button("Find matches", icon=":material/auto_awesome:",
                  width="stretch", on_click=go_to, args=("Find Matches",))

    st.markdown("<div style='height:.6rem'></div>", unsafe_allow_html=True)
    cards = [
        ("🔎", "#fdecec", stats["open_lost"], "Open lost reports"),
        ("✅", "#e6f6ec", stats["open_found"], "Open found reports"),
        ("🤝", "#e8f1fb", stats["resolved"], "Items reunited"),
        ("🗂️", "#f3eafd", len(CLASSES), "Recognised categories"),
    ]
    cols = st.columns(4, gap="medium")
    for col, (icon, bg, num, lbl) in zip(cols, cards):
        col.markdown(
            f"<div class='stat-card'><div class='icon' style='background:{bg}'>{icon}</div>"
            f"<div class='num'>{num}</div><div class='lbl'>{lbl}</div></div>",
            unsafe_allow_html=True)

    st.markdown("<div class='section-title'>How it works</div>"
                "<p class='section-sub'>Three steps from a photograph to a "
                "safe handover.</p>", unsafe_allow_html=True)
    steps = [
        ("Report it", "Upload a clear photo of the lost or found item and "
         "add where and when it happened. The CNN identifies the category "
         "instantly — you can correct it if needed."),
        ("AI matching", "The CNN turns the photo into a 128-dimension "
         "embedding and KNN retrieves the visually closest reports of the "
         "opposite type, ranked with a transparent score breakdown."),
        ("Safe handover", "Contact details stay private. A private "
         "identifying detail and a physical check at a public "
         "place complete the handover safely."),
    ]
    cols = st.columns(3, gap="medium")
    for i, (col, (title, text)) in enumerate(zip(cols, steps), start=1):
        col.markdown(
            f"<div class='step-card'><div class='step-num'>{i}</div>"
            f"<h3>{title}</h3><p>{text}</p></div>", unsafe_allow_html=True)

    st.markdown("<div class='section-title'>Items the AI recognises</div>"
                "<p class='section-sub'>Eleven common campus item categories, "
                "trained from scratch on openly licensed photographs.</p>",
                unsafe_allow_html=True)
    st.markdown("<div class='chip-row'>" + "".join(
        f"<span class='cat-chip'>{esc(DISPLAY[c])}</span>" for c in CLASSES)
        + "</div>", unsafe_allow_html=True)

    st.markdown("<div class='section-title'>Latest reports</div>"
                "<p class='section-sub'>The most recent open lost and found "
                "reports on campus.</p>", unsafe_allow_html=True)
    items = dbmod.list_items(conn)[:6]
    if not items:
        empty_state("📭", "No reports yet",
                    "The board is empty — every report here is submitted by "
                    "a real user. Be the first to report a lost or found "
                    "item and the AI matching will start from your report.")
        cta = st.columns([1, 1, 2.2], gap="medium")
        cta[0].button("Report a lost item", icon=":material/search:",
                      type="primary", width="stretch",
                      on_click=go_to, args=("Report Lost Item",),
                      key="empty_cta_lost")
        cta[1].button("Report a found item", icon=":material/inventory_2:",
                      width="stretch", on_click=go_to,
                      args=("Report Found Item",), key="empty_cta_found")
    else:
        report_grid(conn, items)
        st.markdown("<div style='height:.4rem'></div>", unsafe_allow_html=True)
        if st.session_state.get("is_admin"):
            st.button("Browse all reports", icon=":material/grid_view:",
                      on_click=go_to, args=("Browse Reports",))


def page_report(conn, report_type: str) -> None:
    lost = report_type == "lost"
    page_header(
        "Lost item" if lost else "Found item",
        f"Report a {report_type} item",
        ("Tell us what you lost and upload a photograph — the AI will "
         "search open found reports for the closest matches."
         if lost else
         "Thank you for helping. Upload a photograph of the item you found "
         "and the AI will search open lost reports for its owner."))

    _ver = st.session_state.get(f"form_ver_{report_type}", 0)
    _last = st.session_state.get(f"last_report_{report_type}")
    if _last:
        st.markdown(
            f"<div class='success-card'><h3>✅ {_last['title']}</h3>"
            f"<p>Report #{_last['id']} is now open. Closest matches are "
            f"below the form.</p>"
            f"<p>🔑 Your manage code is <b>{_last['code']}</b> — save a "
            f"screenshot. You will need it to mark this report reunited "
            f"(or use your report phone/email).</p></div>",
            unsafe_allow_html=True)
    left, right = st.columns([1, 1.35], gap="large")
    analysis = None
    image = None
    with left:
        with st.container(border=True):
            st.markdown("<div class='form-section'>1 · Item photograph</div>",
                        unsafe_allow_html=True)
            uploaded = st.file_uploader(
                "Upload a clear photo of the item",
                type=["jpg", "jpeg", "png"], key=f"upload_{report_type}_{_ver}",
                help="A clear, well-lit photo gives the most accurate AI "
                     "recognition and matching.")
            if uploaded is not None:
                image = Image.open(uploaded)
                analysis = analyse_image(image)
                st.markdown(f"<img class='preview-img' "
                            f"src='{pil_data_uri(image)}' alt=''/>",
                            unsafe_allow_html=True)
                ai_result_card(analysis)
                st.caption("Wrong category? You can correct it in the form — "
                           "matching still uses the photograph itself.")
            else:
                empty_state("📷", "No photograph yet",
                            "The AI matching engine works from the photo, "
                            "so a report needs one.")

    _show_form = st.session_state.get(f"show_form_{report_type}_{_ver}", False)
    submitted = False
    with right:
        if analysis is not None and not _show_form:
            st.markdown("<div class='form-section'>2 · Check the matches first — "
                        "your item may already be on the board</div>",
                        unsafe_allow_html=True)
            st.caption("If your item is among these matches, select it and "
                       "contact the reporter — there is no need to create "
                       "a report. If it is not here, add your report with "
                       "the button below.")
            _q = {"category": analysis["category"], "location": "",
                  "item_date": date.today().isoformat()}
            show_matches(_q, analysis["embedding"], conn,
                         "found" if lost else "lost")
            if st.button("❌ My item is not in these results — "
                         "add my report", type="primary",
                         width="stretch", key=f"add_report_{report_type}"):
                st.session_state[f"show_form_{report_type}_{_ver}"] = True
                st.rerun()
        else:
            with st.container(border=True):
                st.markdown("<div class='form-section'>2 · Item details</div>",
                            unsafe_allow_html=True)
                with st.form(f"report_{report_type}", clear_on_submit=True):
                    title = st.text_input(
                        "Title *", placeholder="e.g. Black leather wallet")
                    c1, c2 = st.columns(2)
                    cat_slugs, cat_labels = category_options(conn)
                    default_idx = (cat_slugs.index(analysis["category"])
                                   if analysis and analysis["category"] in cat_slugs else 0)
                    category = c1.selectbox(
                        "Category *", cat_slugs, index=default_idx,
                        format_func=lambda c: cat_labels.get(c, cat_name(c)),
                        key=f"cat_{report_type}_"
                            f"{analysis['category'] if analysis else 'none'}",
                        help="Grouped categories: Electronics & Gadgets, "
                             "Stationery, Clothing, Bags & Accessories, "
                             "Documents & Cards, Other. Pre-filled by the CNN "
                             "when you upload a photo; correct it if needed.")
                    custom_category = ""
                    if category == "other":
                        custom_category = st.text_input(
                            "Write your own category *",
                            placeholder="e.g. Charger, Glasses, Calculator, Jacket",
                            help="It will be added to the category list so "
                                 "matching and search work for it too.")
                    location = c2.selectbox(
                        "Location *", cached_locations(),
                        help="Pick where it was lost/found, or choose Other "
                             "and write your own place.")
                    custom_location = ""
                    if location == "Other":
                        custom_location = st.text_input(
                            "Write the location *",
                            placeholder="e.g. Cafe, Parking, Library, Sports Complex",
                            help="It will be added to the location list for "
                                 "future reports too.")
                    item_date = st.date_input(
                        "Date it was " + ("lost" if lost else "found") + " *",
                        value=date.today(), max_value=date.today())
                    description = st.text_area(
                        "Description",
                        placeholder="Colour, brand, size, distinguishing marks…",
                        help="Never write card numbers, passwords or other "
                             "secrets here — this text is public.")
                    st.markdown("<div class='form-section'>3 · Contact &amp; privacy</div>",
                                unsafe_allow_html=True)
                    st.markdown(
                        "<div class='privacy-note'>🔐 Your contact details are "
                        "<b>never shown publicly</b>. "
                        + ("A finder who leaves their own name and contact can "
                           "see them, so they can call you directly.</div>"
                           if lost else
                           "The owner sees them after answering your private "
                           "detail question — close answers are accepted.</div>"),
                        unsafe_allow_html=True)
                    c3, c4 = st.columns(2)
                    contact_name = c3.text_input("Your name *",
                                                 placeholder="e.g. Ali Raza")
                    contact_info = c4.text_input(
                        "Phone or email *", placeholder="03xx-xxxxxxx")
                    question = ""
                    answer = ""
                    private_mark = ""
                    contact_public = False
                    if lost:
                        private_mark = st.text_input(
                            "Private identifying mark (optional)",
                            placeholder="e.g. small scratch on the back, blue "
                                        "sticker inside",
                            help="Only you and the admin can see this — it is "
                                 "never shown publicly. It helps prove the item "
                                 "is yours at handover.")
                    else:
                        visibility = st.radio(
                            "Your contact visibility",
                            ["🔐 Private — reveal only after a valid answer",
                             "🌐 Public — anyone can see my contact"],
                            help="Private is safer: the owner must answer your "
                                 "private detail question first. Public shows "
                                 "your name and phone/email on the report card "
                                 "for everyone.")
                        contact_public = visibility.startswith("🌐")
                        question = st.text_input(
                            "Private detail question (recommended)",
                            placeholder="e.g. What colour is the keychain "
                                        "attached to it?",
                            help="Ask something only the real owner would know. "
                                 "Leave blank if you want direct contact.")
                        answer = st.text_input(
                            "Expected answer",
                            placeholder="e.g. black",
                            help="Close answers are accepted (dark black, kala "
                                 "etc.). Never shown publicly.")
                    submitted = st.form_submit_button(
                        f"Submit {report_type} report and find matches")

    if submitted:
        errors = []
        if image is None:
            errors.append("Upload a photograph — the AI matching needs it.")
        if not title.strip():
            errors.append("Give the item a title.")
        if category == "other" and not custom_category.strip():
            errors.append("Write your own category, or pick one from the list.")
        if location == "Other" and not custom_location.strip():
            errors.append("Write the location, or pick one from the list.")
        if not contact_name.strip() or not contact_info.strip():
            errors.append("Add your name and a phone number or email so the "
                          "other person can reach you after verification.")
        if bool(question.strip()) != bool(answer.strip()):
            errors.append("Write both the private detail question and its "
                          "expected answer, or leave both blank for direct "
                          "contact.")
        digits = "".join(ch for ch in contact_info if ch.isdigit())
        if contact_info.strip() and "@" not in contact_info and len(digits) < 10:
            errors.append("Phone number looks incomplete — write a full "
                          "number like 03xx-xxxxxxx, or an email address.")
        if errors:
            for error in errors:
                st.error(error)
            return
        if category == "other" and custom_category.strip():
            category = dbmod.add_category(conn, custom_category, "Other")
        if location == "Other" and custom_location.strip():
            location = dbmod.add_location(conn, custom_location)
        item = {
            "report_type": report_type, "title": title.strip(),
            "category": category, "description": description.strip(),
            "location": location, "item_date": item_date.isoformat(),
            "image_data": save_upload(image),
            "predicted_category": analysis["category"],
            "prediction_confidence": analysis["confidence"],
            "contact_name": contact_name.strip(),
            "contact_info": contact_info.strip(),
            "verification_question": question.strip(),
            "verification_answer": answer.strip(),
            "private_mark": private_mark.strip(),
            "contact_public": 1 if contact_public else 0,
        }
        manage_code = f"{random.randint(0, 999999):06d}"
        item["manage_code"] = manage_code
        item_id = dbmod.add_item(conn, item, embedding=analysis["embedding"])
        clear_caches()
        st.session_state[f"last_report_{report_type}"] = {
            "id": item_id, "code": manage_code,
            "title": f"{report_type.title()} item reported!",
            "item": item, "embedding": analysis["embedding"]}
        st.session_state[f"form_ver_{report_type}"] = _ver + 1
        queue_toast(f"✅ {report_type.title()} item reported! "
                    f"Report #{item_id} saved.")
        st.rerun()
    _last = st.session_state.get(f"last_report_{report_type}")
    if _last:
        st.markdown("### Closest matches for your report")
        show_matches(_last["item"], _last["embedding"], conn,
                     "found" if lost else "lost")


def page_match(conn) -> None:
    page_header(
        "AI matching",
        "Find matches for a photograph",
        "Upload a photo without creating a report. The CNN recognises the "
        "item and KNN ranks the closest open reports with an explainable "
        "score for every match.")

    left, right = st.columns([1, 1.35], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("<div class='form-section'>Your photograph</div>",
                        unsafe_allow_html=True)
            looking_for = st.segmented_control(
                "I am looking for an item that was",
                ["found", "lost"], default="found",
                format_func=lambda v: v.title(), key="match_direction")
            uploaded = st.file_uploader(
                "Upload a clear photo of the item",
                type=["jpg", "jpeg", "png"], key="match_upload")
            location = st.selectbox(
                "Location (optional — improves ranking)",
                ["Any location"] + [loc for loc in cached_locations()
                                    if loc != "Other"])
            query_date = st.date_input("Date (optional)",
                                       value=date.today(),
                                       max_value=date.today())
            if uploaded is None:
                empty_state("🖼️", "Waiting for a photograph",
                            "Matches appear here as soon as you upload one.")

    with right:
        if uploaded is None:
            if cached_stats()["total"] == 0:
                empty_state("📭", "No reports to match against yet",
                            "The board is currently empty, so there is "
                            "nothing to match a photograph against. "
                            "Matching starts working as soon as users "
                            "submit lost and found reports — add the "
                            "first report to get started.")
                return
            empty_state("🎯", "How matching works",
                        "Image similarity counts for 65% of the score, "
                        "category 20%, location 10% and date closeness 5%. "
                        "Upload a photo to see ranked matches with the full "
                        "breakdown for each one.")
            return
        image = Image.open(uploaded)
        analysis = analyse_image(image)
        c1, c2 = st.columns([1, 1.4], gap="medium")
        c1.markdown(f"<img class='preview-img' src='{pil_data_uri(image)}' "
                    f"alt=''/>", unsafe_allow_html=True)
        with c2:
            ai_result_card(analysis)
        query = {"category": analysis["category"],
                 "location": "" if location == "Any location" else location,
                 "item_date": query_date.isoformat()}
        show_matches(query, analysis["embedding"], conn,
                     looking_for or "found")


def page_browse(conn) -> None:
    page_header(
        "All reports",
        "Browse reports",
        "Search every open lost and found report. Open a card's "
        "verification panel to contact the reporter safely.")

    with st.container(border=True):
        cols = st.columns([1, 1, 1.6], gap="medium")
        report_type = cols[0].segmented_control(
            "Type", ["All", "lost", "found"], default="All",
            format_func=lambda v: v.title(), key="browse_type")
        cat_slugs, cat_labels = category_options(conn)
        category = cols[1].selectbox(
            "Category", ["All"] + cat_slugs,
            format_func=lambda c: "All categories" if c == "All"
            else cat_labels.get(c, cat_name(c)))
        search = cols[2].text_input(
            "Search", placeholder="Title, description or location…")
    items = dbmod.list_items(
        conn,
        report_type=None if report_type in (None, "All") else report_type,
        category=category, search=search.strip())
    st.markdown(f"<p class='section-sub' style='margin-top:1rem'>"
                f"<b>{len(items)}</b> open report(s) found</p>",
                unsafe_allow_html=True)
    if not items:
        if cached_stats()["total"] == 0:
            empty_state("📭", "No reports yet",
                        "Nobody has reported an item so far. Reports "
                        "submitted by users will appear here — be the "
                        "first to add one.")
            cta = st.columns([1, 1, 2.2], gap="medium")
            cta[0].button("Report a lost item", icon=":material/search:",
                          type="primary", width="stretch",
                          on_click=go_to, args=("Report Lost Item",),
                          key="browse_cta_lost")
            cta[1].button("Report a found item",
                          icon=":material/inventory_2:", width="stretch",
                          on_click=go_to, args=("Report Found Item",),
                          key="browse_cta_found")
        else:
            empty_state("🔍", "No reports match your filters",
                        "Try a different category or clear the search text.")
        return
    report_grid(conn, items)


def page_model() -> None:
    page_header(
        "Under the hood",
        "Model & evaluation",
        "Only the two permitted algorithms power this project — a CNN "
        "trained from scratch and KNN retrieval. No ready-made AI service, "
        "and every number below is measured on photographs the model never "
        "saw during training.")
    if not METRICS_PATH.exists():
        st.info("Metrics file not found - run `python src/train.py` first.")
        return
    metrics = json.loads(METRICS_PATH.read_text())

    cards = [
        ("🎯", "#e6f6ec", f"{metrics['accuracy']:.1%}", "Test accuracy"),
        ("⚖️", "#e8f1fb", f"{metrics['macro_f1']:.1%}", "Macro F1 score"),
        ("🥇", "#fffaeb", f"{metrics['retrieval']['recall_at_1']:.1%}",
         "Retrieval Recall@1"),
        ("🏆", "#f3eafd", f"{metrics['retrieval']['recall_at_5']:.1%}",
         "Retrieval Recall@5"),
    ]
    cols = st.columns(4, gap="medium")
    for col, (icon, bg, num, lbl) in zip(cols, cards):
        col.markdown(
            f"<div class='stat-card'><div class='icon' style='background:{bg}'>{icon}</div>"
            f"<div class='num'>{num}</div><div class='lbl'>{lbl}</div></div>",
            unsafe_allow_html=True)
    sizes = metrics["dataset_sizes"]
    st.caption(f"Evaluated on {metrics['test_images']} unseen test images "
               f"(train {sizes['train']} / validation {sizes['val']} / "
               f"test {sizes['test']}), split by source photograph so no "
               "image can leak between splits.")

    st.markdown("<div class='section-title'>The two algorithms</div>",
                unsafe_allow_html=True)
    cols = st.columns(2, gap="medium")
    cols[0].markdown(
        "<div class='step-card'><h3>🧠 Convolutional Neural Network</h3>"
        "<p>Four convolutional blocks, global average pooling, a 128-unit "
        "embedding layer and a softmax classifier — about 260k parameters, "
        "implemented and trained from scratch in NumPy. It predicts the "
        "item category and produces the image embedding used for "
        "matching.</p></div>", unsafe_allow_html=True)
    cols[1].markdown(
        "<div class='step-card'><h3>🎯 K-Nearest Neighbours</h3>"
        "<p>Cosine-distance KNN over the CNN embeddings retrieves the "
        "visually closest reports of the opposite type. The final score "
        "adds transparent context signals — category, location and date — "
        "so every match can be explained.</p></div>", unsafe_allow_html=True)

    st.markdown("<div class='section-title'>Training evidence</div>",
                unsafe_allow_html=True)
    cols = st.columns(2, gap="medium")
    for col, fname, caption in [
            (cols[0], "confusion_matrix.png", "Confusion matrix on the test set"),
            (cols[1], "training_curves.png", "Training loss and accuracy")]:
        path = ROOT / "model" / fname
        if path.exists():
            with col:
                with st.container(border=True):
                    st.image(str(path), width="stretch")
                    st.caption(caption)

    st.markdown("<div class='section-title'>Per-category results</div>"
                "<p class='section-sub'>Precision, recall and F1 for each "
                "of the eleven item categories on the unseen test set.</p>",
                unsafe_allow_html=True)
    with st.container(border=True):
        st.dataframe(
            [{"Category": DISPLAY[c], "Precision": v["precision"],
              "Recall": v["recall"], "F1": v["f1"],
              "Test images": v["support"]}
             for c, v in metrics["per_class"].items()],
            width="stretch", hide_index=True,
            column_config={
                "Precision": st.column_config.ProgressColumn(
                    "Precision", min_value=0, max_value=1, format="%.2f"),
                "Recall": st.column_config.ProgressColumn(
                    "Recall", min_value=0, max_value=1, format="%.2f"),
                "F1": st.column_config.ProgressColumn(
                    "F1", min_value=0, max_value=1, format="%.2f"),
            })

    st.markdown("<div class='section-title'>Known limitations</div>",
                unsafe_allow_html=True)
    limits = [
        ("Eleven categories", "The CNN recognises 11 common categories; "
         "unusual items fall back to the closest one, so the reporter can "
         "always correct the category."),
        ("Similarity ≠ ownership", "Visual similarity is not proof of "
         "ownership — the private identifying detail and a physical check "
         "complete the handover."),
        ("Photo quality", "Training photographs come from public datasets, "
         "so very dark or blurry campus photos may match less reliably."),
    ]
    cols = st.columns(3, gap="medium")
    for col, (title, text) in zip(cols, limits):
        col.markdown(f"<div class='step-card'><h3>{title}</h3><p>{text}</p></div>",
                     unsafe_allow_html=True)


# ------------------------------------------------------------------ welcome / admin
def page_welcome(conn) -> None:
    """Full-screen split landing: story on the left, entry panel right."""
    st.markdown(
        "<style>"
        "section[data-testid='stSidebar']{display:none!important;}"
        ".stApp{background:"
        "radial-gradient(1000px 560px at 88% -10%,rgba(45,212,191,.34),transparent 60%),"
        "radial-gradient(820px 520px at -12% 108%,rgba(14,165,183,.30),transparent 60%),"
        "linear-gradient(124deg,#04222f 0%,#07384d 46%,#0b5e57 108%)!important;"
        "background-attachment:fixed!important;}"
        ".block-container{max-width:none!important;width:100%!important;"
        "min-height:100vh;"
        "padding:clamp(2rem,6vh,4.5rem) clamp(1.4rem,5vw,6rem) "
        "clamp(2rem,5vh,3.5rem)!important;}"
        ".st-key-wl_panel{background:#ffffff!important;max-width:580px;"
        "margin-left:auto;width:100%;"
        "border:none!important;border-radius:26px!important;"
        "padding:1.5rem 1.7rem!important;color:#0f2233!important;"
        "box-shadow:0 36px 70px -30px rgba(0,0,0,.65)!important;}"
        ".st-key-wl_panel h2{color:#0f2233!important;}"
        ".st-key-wl_panel .wl-panel-head p,"
        ".st-key-wl_panel .wl-admin-note{color:#43596b!important;}"
        ".st-key-wl_panel .wl-divider{color:#5b7186!important;}"
        ".st-key-wl_panel label,.st-key-wl_panel label p{"
        "color:#0f2233!important;}"
        "@media (max-width:900px){.block-container{padding:1.6rem 1.2rem!important;"
        "justify-content:flex-start;}}"
        "</style>", unsafe_allow_html=True)
    stats = cached_stats()
    left, right = st.columns([1.55, 1], gap="large",
                             vertical_alignment="center")
    with left:
        st.markdown(
            "<div class='wl-brand'><div class='mark'>🔎</div><div>"
            "<div class='name'>Lost &amp; Found AI</div>"
            "<div class='sub'>Air University · Kamra Campus</div></div></div>"
            "<span class='wl-eyebrow'>AI-powered campus lost &amp; found</span>"
            "<div class='wl-h1'>Lost something?<br/>Let "
            "<span class='accent'>AI</span> find its way back.</div>"
            "<p class='wl-p'>Report a lost or found item with a photograph. "
            "Our neural network recognises it and ranks the closest reports, "
            "so belongings return to their real owners — safely.</p>"
            "<div class='wl-feats'>"
            "<div class='wl-feat'><div class='tick'>✓</div><div>"
            "<b>CNN image recognition</b> — the item category is identified "
            "from its photo instantly.</div></div>"
            "<div class='wl-feat'><div class='tick'>✓</div><div>"
            "<b>Explainable AI matching</b> — every match score shows "
            "exactly why it matched.</div></div>"
            "<div class='wl-feat'><div class='tick'>✓</div><div>"
            "<b>Privacy-safe handover</b> — a private identifying detail "
            "protects the real owner.</div></div>"
            "</div>"
            "<div class='wl-stats'>"
            f"<div class='wl-stat'><div class='n'>{stats['open_lost']}</div>"
            "<div class='t'>Open lost</div></div>"
            f"<div class='wl-stat'><div class='n'>{stats['open_found']}</div>"
            "<div class='t'>Open found</div></div>"
            f"<div class='wl-stat'><div class='n'>{stats['resolved']}</div>"
            "<div class='t'>Reunited</div></div>"
            "<div class='wl-stat'><div class='n'>11</div>"
            "<div class='t'>AI categories</div></div>"
            "</div>"
            "<p class='wl-foot'>Artificial Intelligence CCA Project · "
            "Wasif Ali (245187) · Haseeb Shah (245391) · BSCS-F24B · "
            "Instructor: Mustajab Hussain</p>",
            unsafe_allow_html=True)
    with right, st.container(border=True, key="wl_panel"):
        st.markdown(
            "<div class='wl-panel-head'><h2>Welcome</h2>"
            "<p>How would you like to continue? Students do not need an "
            "account — just continue as guest.</p></div>",
            unsafe_allow_html=True)
        if st.button("Continue as Guest →", type="primary", width="stretch"):
            st.session_state["entered"] = True
            st.session_state["is_admin"] = False
            st.session_state["page"] = "Home"
            st.rerun()
        st.markdown("<div class='wl-divider'>Admin only</div>",
                    unsafe_allow_html=True)
        st.markdown(
            "<p class='wl-admin-note'>🛡️ Campus lost &amp; found office: "
            "manage categories, locations, claims and every report.</p>",
            unsafe_allow_html=True)
        with st.form("admin_login"):
            password = st.text_input("Admin password", type="password",
                                     placeholder="Enter admin password")
            submitted = st.form_submit_button("Login as Admin",
                                              width="stretch")
        if submitted:
            if admin_password_ok(password):
                st.session_state["entered"] = True
                st.session_state["is_admin"] = True
                st.session_state["page"] = "Admin Panel"
                st.rerun()
            else:
                st.error("Wrong admin password. Students should use "
                         "“Continue as Guest” — no password needed there.")


def page_admin(conn) -> None:
    if not st.session_state.get("is_admin"):
        st.error("Admin login required.")
        return
    page_header(
        "Admin panel",
        "Manage categories, reports and the board",
        "Only the admin sees this page. Category changes appear "
        "immediately in the report form and browse filters.")
    stats = cached_stats()
    cols = st.columns(4)
    for col, label, value in zip(
            cols,
            ["Open lost", "Open found", "Reunited", "Total reports"],
            [stats["open_lost"], stats["open_found"],
             stats["resolved"], stats["total"]]):
        col.metric(label, value)

    st.markdown("<div class='section-title'>Categories</div>",
                unsafe_allow_html=True)
    st.caption("Main groups: Electronics & Gadgets, Stationery, Clothing, "
               "Bags & Accessories, Documents & Cards, Other. The CNN "
               "auto-recognises its 11 trained categories; admin-added "
               "categories are selected manually and still match by photo.")
    with st.form("add_category", clear_on_submit=True):
        c1, c2 = st.columns([1.4, 1])
        new_name = c1.text_input("New category name",
                                 placeholder="e.g. ID Card, Charger, Jacket")
        new_group = c2.selectbox("Main group", dbmod.CATEGORY_GROUPS)
        if st.form_submit_button("Add category", type="primary"):
            if new_name.strip():
                dbmod.add_category(conn, new_name, new_group)
                clear_caches()
                st.success(f"Category “{new_name.strip().title()}” added "
                           f"under {new_group}.")
                st.rerun()
            else:
                st.error("Write a category name first.")

    cats = cached_categories(only_active=False)
    counts = {r["category"]: r for r in dbmod.category_counts(conn)}
    for cat in cats:
        with st.expander(
                f"{cat['group_name']} — {cat['name']}"
                + ("" if cat["active"] else "  (disabled)")
                + f"  ·  {counts.get(cat['slug'], {}).get('total', 0)} reports"):
            with st.form(f"edit_cat_{cat['slug']}", clear_on_submit=True):
                e1, e2, e3 = st.columns([1.4, 1, 0.7])
                name = e1.text_input("Name", value=cat["name"])
                group = e2.selectbox(
                    "Main group", dbmod.CATEGORY_GROUPS,
                    index=dbmod.CATEGORY_GROUPS.index(cat["group_name"])
                    if cat["group_name"] in dbmod.CATEGORY_GROUPS else 0)
                active = e3.checkbox("Active", value=bool(cat["active"]))
                if cat["cnn_class"]:
                    st.caption("CNN auto-recognises this category from a photo.")
                if st.form_submit_button("Save"):
                    dbmod.update_category(conn, cat["slug"], name, group, active)
                    clear_caches()
                    st.success("Category updated.")
                    st.rerun()

    st.markdown("<div class='section-title'>Locations</div>",
                unsafe_allow_html=True)
    st.caption("Places users can pick in the report form. Users can also "
               "choose Other and write their own place, which is added here.")
    with st.form("add_location", clear_on_submit=True):
        l1, l2 = st.columns([2, 1])
        new_location = l1.text_input(
            "New location", placeholder="e.g. Cafe, Parking, Library")
        l2.markdown("<div style='height:1.8rem'></div>", unsafe_allow_html=True)
        if l2.form_submit_button("Add location", type="primary"):
            if new_location.strip():
                dbmod.add_location(conn, new_location)
                clear_caches()
                st.success(f"Location “{new_location.strip().title()}” added.")
                st.rerun()
            else:
                st.error("Write a location name first.")
    ensure = cached_locations(only_active=False)
    active_names = set(cached_locations())
    for loc in ensure:
        with st.expander(loc + ("" if loc in active_names else "  (disabled)")):
            with st.form(f"edit_loc_{dbmod.slugify(loc)}", clear_on_submit=True):
                e1, e2 = st.columns([2, 0.7])
                renamed = e1.text_input("Name", value=loc)
                loc_active = e2.checkbox("Active", value=loc in active_names)
                if st.form_submit_button("Save"):
                    dbmod.update_location(conn, loc, renamed, loc_active)
                    clear_caches()
                    st.success("Location updated.")
                    st.rerun()

    st.markdown("<div class='section-title'>Recent claims</div>",
                unsafe_allow_html=True)
    st.caption("Every contact request is recorded here, including answers "
               "that did not match, so genuine owners can still be helped.")
    claims = dbmod.list_claims(conn)
    if not claims:
        st.caption("No claims yet.")
    for claim in claims[:20]:
        mark = "✅ verified" if claim.get("verified") else "⚠️ answer did not match"
        st.markdown(
            f"- **{esc(claim.get('item_title') or 'Item')}** "
            f"({esc(claim.get('item_type') or '')}) — "
            f"{esc(claim.get('claimant_name') or 'Unknown')} · "
            f"{esc(claim.get('claimant_contact') or 'no contact')} · {mark}"
            + (f" · “{esc(claim['message'])}”" if claim.get("message") else ""))

    st.markdown("<div class='section-title'>All reports</div>",
                unsafe_allow_html=True)
    items = dbmod.list_items(conn, only_open=False)
    if not items:
        empty_state("📭", "No reports yet",
                    "Reports submitted by guests will appear here for review.")
    for item in items:
        with st.container(border=True):
            a, b, c = st.columns([3, 1, 1])
            a.markdown(
                f"**#{item['id']} · {esc(item['title'])}**  \n"
                f"{item['report_type'].title()} · {cat_name(item['category'])} · "
                f"{esc(item['location'])} · {esc(item['item_date'])} · "
                f"status: {item['status']}  \n"
                f"Contact: {esc(item['contact_name'])} — {esc(item['contact_info'])}")
            if item["status"] == "open":
                if b.button("Mark resolved", key=f"adm_res_{item['id']}"):
                    dbmod.mark_resolved(conn, item["id"])
                    clear_caches()
                    st.rerun()
            if c.button("Delete", key=f"adm_del_{item['id']}"):
                dbmod.delete_item(conn, item["id"])
                clear_caches()
                st.rerun()


# ------------------------------------------------------------------ shell
def sidebar(conn) -> str:
    stats = cached_stats()
    with st.sidebar:
        st.markdown(
            "<div class='brand'><div class='brand-mark'>"
            "<svg width='26' height='26' viewBox='0 0 24 24' fill='none' "
            "stroke='white' stroke-width='2.4' stroke-linecap='round'>"
            "<circle cx='10.5' cy='10.5' r='6.5'/><path d='M15.5 15.5 L21 21'/>"
            "</svg></div><div><div class='brand-name'>Lost &amp; Found AI</div>"
            "<div class='brand-sub'>Campus item recovery, powered by CNN + KNN</div>"
            "</div></div>", unsafe_allow_html=True)
        st.markdown("<div class='nav-label'>Menu</div>", unsafe_allow_html=True)
        current = st.session_state.get("page", "Home")
        nav_pages = list(PAGES)
        if st.session_state.get("is_admin"):
            nav_pages += ADMIN_PAGES
        for name, icon in nav_pages:
            st.button(name, icon=icon, width="stretch",
                      type="primary" if name == current else "secondary",
                      key=f"nav_{name}", on_click=go_to, args=(name,))
        if st.session_state.get("is_admin"):
            st.markdown("<span class='admin-badge'>🛡️ Admin mode</span>",
                        unsafe_allow_html=True)
        if st.button("Switch user / Logout", icon=":material/logout:",
                     width="stretch", key="nav_logout"):
            st.session_state["entered"] = False
            st.session_state["is_admin"] = False
            st.session_state["page"] = "Home"
            st.rerun()
        st.markdown(
            f"<div class='side-card'><b>Live board</b>"
            f"<div class='side-stats'>"
            f"<div class='side-stat'><div class='n'>{stats['open_lost']}</div>"
            f"<div class='t'>Lost</div></div>"
            f"<div class='side-stat'><div class='n'>{stats['open_found']}</div>"
            f"<div class='t'>Found</div></div>"
            f"<div class='side-stat'><div class='n'>{stats['resolved']}</div>"
            f"<div class='t'>Reunited</div></div></div></div>"
            f"<div class='side-card'><b>Artificial Intelligence CCA Project</b><br/>"
            f"<span class='dim'>Wasif Ali (245187) · Haseeb Shah (245391)<br/>"
            f"Instructor: Mustajab Hussain<br/>"
            f"Air University, Kamra Campus · BSCS-F24B</span></div>",
            unsafe_allow_html=True)
    return st.session_state.get("page", "Home")


def main() -> None:
    conn = get_conn()
    _toast = st.session_state.pop("pending_toast", None)
    if _toast:
        st.toast(_toast)
    if not st.session_state.get("entered"):
        page_welcome(conn)
        return
    page = sidebar(conn)
    if page == "Admin Panel" and st.session_state.get("is_admin"):
        page_admin(conn)
    elif page == "Admin Panel":
        page_home(conn)
    elif page == "Home":
        page_home(conn)
    elif page == "Report Lost Item":
        page_report(conn, "lost")
    elif page == "Report Found Item":
        page_report(conn, "found")
    elif page == "Find Matches":
        page_match(conn)
    elif page == "Browse Reports" and st.session_state.get("is_admin"):
        page_browse(conn)
    elif page == "Model & Evaluation" and st.session_state.get("is_admin"):
        page_model()
    else:
        page_home(conn)
    st.markdown(
        "<div class='footer'><span>Lost &amp; Found AI — CNN + KNN campus "
        "item recovery</span><span>Wasif Ali · Haseeb Shah · Air University "
        "Kamra</span></div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
