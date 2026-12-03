"""2BTREND Ad Studio - Streamlit front end (Streamlit Community Cloud).

Thin UI over the existing adgen package. Run: streamlit run streamlit_app.py
"""

import os
import shutil
import subprocess
import tempfile
import time
import uuid
import zipfile

import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)  # fonts/ and assets/ are referenced relative to the repo root

from adgen.brand import get_brand, resolve_brand_path, save_brand  # noqa: E402
from adgen.captions import make_caption  # noqa: E402
from adgen.config import load_config  # noqa: E402
from adgen.designs import (SIZES, SIZE_NAMES_AR, TEMPLATE_NAMES_AR,  # noqa: E402
                           make_designs)
from adgen.music import MOODS  # noqa: E402
from adgen.pipeline import ASPECTS, make_ad  # noqa: E402
from adgen.voices import list_edge_voices  # noqa: E402

ASPECT_NAMES_AR = {"wide": "عريض 16:9", "square": "مربع 1:1",
                   "vertical": "عمودي 9:16"}
WORK = os.path.join(tempfile.gettempdir(), "2btrend")
os.makedirs(WORK, exist_ok=True)

STAGES_AR = [
    ("writing the script", "جاري كتابة السكريبت..."),
    ("recording the voiceover", "جاري تسجيل التعليق الصوتي..."),
    ("mixing the music", "جاري دمج الموسيقى..."),
    ("rendering scenes", "جاري تنفيذ المشاهد..."),
    ("assembling the final ad", "جاري تجميع الإعلان النهائي..."),
    ("done", "تم الانتهاء"),
]

st.set_page_config(page_title="2BTREND Ad Studio", page_icon="🎬",
                   layout="centered")
st.markdown(
    """<style>
    html, body, [data-testid="stAppViewContainer"], .stMarkdown,
    label, .stTextInput, .stTextArea, .stSelectbox, .stRadio, .stTabs
    { direction: rtl; text-align: right; }
    textarea, input { direction: rtl; text-align: right; }
    </style>""", unsafe_allow_html=True)


@st.cache_resource
def _install_fonts():
    """Make the bundled Arabic fonts visible to ffmpeg/libass."""
    dst = os.path.expanduser("~/.fonts")
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(os.path.join(ROOT, "fonts")):
        shutil.copy(os.path.join(ROOT, "fonts", f), dst)
    try:
        subprocess.run(["fc-cache", "-f", dst], capture_output=True,
                       timeout=60)
    except Exception:
        pass
    return True


_install_fonts()


def _stage_ar(msg):
    for key, ar in STAGES_AR:
        if msg.startswith(key):
            if key in ("rendering scenes", "assembling the final ad"):
                return f"{ar} {msg[msg.find('('):]}" if "(" in msg else ar
            return ar
    return msg


def _save(upload):
    ext = os.path.splitext(upload.name)[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
        ext = ".jpg"
    path = os.path.join(WORK, f"up-{uuid.uuid4().hex}{ext}")
    with open(path, "wb") as f:
        f.write(upload.getbuffer())
    return path


def _cap_text(c):
    if isinstance(c, dict):
        return f"{c.get('caption', '')}\n\n{c.get('hashtags', '')}"
    return str(c)


brand = get_brand()
cfg = load_config()

logo = resolve_brand_path(brand, "logo_path")
if os.path.exists(logo):
    st.image(logo, width=220)
st.title("2BTREND Ad Studio")

tab_video, tab_design, tab_brand = st.tabs(
    ["🎬 إعلان فيديو", "🖼️ تصميم سوشيال", "⚙️ الهوية"])

# ---------------------------------------------------------- voices
edge = list_edge_voices()
egy = [v for v in edge if v["egyptian"]]
other = [v for v in edge if not v["egyptian"]]
VOICE_OPTIONS = {"ريانه - مصري (أنثى)": "ar-EG-SalmaNeural",
                 "ريان - مصري (ذكر)": "ar-EG-ShakirNeural"}
for v in egy + other:
    VOICE_OPTIONS.setdefault(v["label"], v["id"])
voice_labels = list(VOICE_OPTIONS)

# ---------------------------------------------------------- video tab
with tab_video:
    name = st.text_input("اسم المنتج", key="v_name")
    brief = st.text_area("وصف قصير / العرض", key="v_brief", height=100)
    main_photo = st.file_uploader("صورة المنتج (أساسية)",
                                  type=["jpg", "jpeg", "png", "webp"],
                                  key="v_photo")
    extra = st.file_uploader("صور إضافية (اختياري، للمشاهد)",
                             type=["jpg", "jpeg", "png", "webp"],
                             accept_multiple_files=True, key="v_extra")
    aspects = st.multiselect(
        "المقاسات", list(ASPECTS), default=[brand["default_aspect"]],
        format_func=lambda a: ASPECT_NAMES_AR[a])
    default_idx = 0
    for i, lbl in enumerate(voice_labels):
        if VOICE_OPTIONS[lbl] == brand["default_voice"]:
            default_idx = i
            break
    voice_label = st.selectbox("الصوت", voice_labels, index=default_idx)
    mood_ids = list(MOODS)
    mood = st.selectbox(
        "مزاج الموسيقى", mood_ids,
        index=mood_ids.index(brand["default_mood"])
        if brand["default_mood"] in mood_ids else 0,
        format_func=lambda m: f"{m} - {MOODS[m]['desc']}")
    captions = st.checkbox("ترجمة محروقة على الفيديو", value=True)

    if st.button("🎬 اعمل الإعلان", type="primary", key="v_go"):
        if not name.strip():
            st.error("اكتب اسم المنتج الأول")
        elif not main_photo:
            st.error("ارفع صورة المنتج على الأقل")
        elif not aspects:
            st.error("اختار مقاس واحد على الأقل")
        else:
            photos = [_save(main_photo)] + [_save(f) for f in extra]
            t0 = time.time()
            job_root = os.path.join(WORK, f"run-{uuid.uuid4().hex[:8]}")
            os.makedirs(job_root, exist_ok=True)
            with st.status("بدأنا الشغل...", expanded=True) as status:
                try:
                    results, stats = make_ad(
                        product_name=name.strip(), brief=brief.strip(),
                        photos=photos, aspects=aspects,
                        voice=VOICE_OPTIONS[voice_label], mood=mood,
                        captions=captions, config=cfg, work_root=job_root,
                        progress_cb=lambda m: status.update(
                            label=_stage_ar(m)))
                    status.update(
                        label=f"تم في {int(time.time() - t0)} ثانية",
                        state="complete")
                    out = []
                    for r in results:
                        with open(r["path"], "rb") as f:
                            out.append((r, f.read()))
                    st.session_state["video_out"] = {
                        "items": out, "caption": stats["caption"],
                        "secs": int(time.time() - t0)}
                except Exception as exc:
                    status.update(label="حصلت مشكلة", state="error")
                    st.error(str(exc))
                finally:  # clean intermediates and uploads
                    shutil.rmtree(job_root, ignore_errors=True)
                    for p in photos:
                        try:
                            os.remove(p)
                        except OSError:
                            pass

    res = st.session_state.get("video_out")
    if res:
        for r, data in res["items"]:
            st.subheader(ASPECT_NAMES_AR[r["aspect"]])
            st.video(data)
            st.download_button(
                f"⬇️ تحميل ({r['size_mb']} MB)", data,
                file_name=f"2btrend-{r['aspect']}.mp4", mime="video/mp4",
                key=f"dl_{r['aspect']}")
        cap = res["caption"]
        st.subheader("الكابشن والهاشتاجات")
        st.code(_cap_text(cap), language=None)

# ---------------------------------------------------------- design tab
with tab_design:
    d_name = st.text_input("اسم المنتج", key="d_name")
    d_brief = st.text_area("وصف قصير", key="d_brief", height=80)
    d_price = st.text_input("السعر (اختياري)", key="d_price")
    d_photo = st.file_uploader("صورة المنتج",
                               type=["jpg", "jpeg", "png", "webp"],
                               key="d_photo")
    tmpl_ids = ["auto"] + list(TEMPLATE_NAMES_AR)
    tmpl = st.selectbox(
        "القالب", tmpl_ids,
        format_func=lambda t: "تلقائي" if t == "auto"
        else TEMPLATE_NAMES_AR[t])
    sizes = st.multiselect("المقاسات", list(SIZES),
                           default=list(SIZES),
                           format_func=lambda s: SIZE_NAMES_AR[s])
    if st.button("🖼️ اعمل التصميم", type="primary", key="d_go"):
        if not d_name.strip():
            st.error("اكتب اسم المنتج الأول")
        elif not d_photo:
            st.error("ارفع صورة المنتج")
        elif not sizes:
            st.error("اختار مقاس واحد على الأقل")
        else:
            p = _save(d_photo)
            out_dir = os.path.join(WORK, f"des-{uuid.uuid4().hex[:8]}")
            try:
                with st.spinner("جاري التصميم..."):
                    rs = make_designs(
                        d_name.strip(), d_brief.strip(), p,
                        resolve_brand_path(get_brand(), "logo_path"),
                        sizes, tmpl, d_price.strip(), out_dir)
                    items = []
                    for r in rs:
                        with open(r["path"], "rb") as f:
                            items.append((r, f.read()))
                st.session_state["design_out"] = {
                    "items": items,
                    "caption": make_caption(d_name.strip(),
                                            d_brief.strip(), "design")}
            except Exception as exc:
                st.error(str(exc))
            finally:
                shutil.rmtree(out_dir, ignore_errors=True)
                try:
                    os.remove(p)
                except OSError:
                    pass
    dres = st.session_state.get("design_out")
    if dres:
        for r, data in dres["items"]:
            lbl = (f"{SIZE_NAMES_AR[r['size_key']]} - "
                   f"{TEMPLATE_NAMES_AR[r['template']]}")
            st.image(data, caption=lbl)
            st.download_button(
                f"⬇️ تحميل {lbl}", data,
                file_name=os.path.basename(r["path"]), mime="image/png",
                key=f"dd_{r['path']}")
        st.subheader("الكابشن والهاشتاجات")
        c = dres["caption"]
        st.code(_cap_text(c), language=None)

# ---------------------------------------------------------- brand tab
with tab_brand:
    st.caption("الإعدادات دي بتتحفظ على السيرفر وقد ترجع للافتراضي "
               "لما التطبيق ينام ويصحى.")
    b = get_brand()
    b["default_voice"] = VOICE_OPTIONS[st.selectbox(
        "الصوت الافتراضي", voice_labels,
        index=[VOICE_OPTIONS[x] for x in voice_labels].index(
            b["default_voice"])
        if b["default_voice"] in VOICE_OPTIONS.values() else 0,
        key="b_voice")]
    b["default_aspect"] = st.selectbox(
        "المقاس الافتراضي", list(ASPECTS),
        index=list(ASPECTS).index(b["default_aspect"]),
        format_func=lambda a: ASPECT_NAMES_AR[a], key="b_aspect")
    b["default_mood"] = st.selectbox(
        "مزاج الموسيقى الافتراضي", list(MOODS),
        index=list(MOODS).index(b["default_mood"])
        if b["default_mood"] in MOODS else 0, key="b_mood")
    b["colors"]["accent"] = st.color_picker("لون التمييز",
                                            b["colors"]["accent"])
    new_logo = st.file_uploader("لوجو جديد (PNG شفاف)", type=["png"],
                                key="b_logo")
    if st.button("حفظ", key="b_save"):
        if new_logo:
            dest = os.path.join(ROOT, "assets", "logo", "logo.png")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(new_logo.getbuffer())
            b["logo_path"] = "assets/logo/logo.png"
        save_brand(b)
        st.success("اتحفظ")
