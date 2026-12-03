#!/usr/bin/env python3
"""2BTREND Ad Studio - web app (Flask, Arabic RTL, port 8000).

Tabs: video ads, static designs, brand settings.
Run:  python3 app.py     Open: http://localhost:8000
"""

import os
import threading
import uuid
import zipfile

from flask import (Flask, jsonify, render_template, request,
                   send_from_directory)
from werkzeug.utils import secure_filename

from adgen.brand import get_brand, resolve_brand_path, save_brand
from adgen.config import PROJECT_ROOT, load_config
from adgen.designs import SIZES, SIZE_NAMES_AR, TEMPLATE_NAMES_AR, make_designs
from adgen.music import MOODS
from adgen.pipeline import ASPECTS, make_ad
from adgen.voices import list_edge_voices, list_gemini_voices

UPLOAD_DIR = os.path.join(PROJECT_ROOT, "uploads")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "outputs")
ALLOWED = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

ASPECT_NAMES_AR = {"wide": "عريض 16:9", "square": "مربع 1:1",
                   "vertical": "عمودي 9:16"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # 60MB of uploads

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

JOBS = {}  # job_id -> {state, stage, error, videos, caption}


def _save_upload(f):
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ALLOWED:
        ext = ".jpg"
    path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
    f.save(path)
    return path


# ------------------------------------------------------------ pages

@app.get("/")
def index():
    cfg = load_config()
    brand = get_brand()
    voices = list_edge_voices()
    return render_template(
        "index.html", brand=brand,
        egyptian_voices=[v for v in voices if v["egyptian"]],
        other_voices=[v for v in voices if not v["egyptian"]],
        gemini_voices=list_gemini_voices(cfg),
        moods=[{"id": k, "desc": v["desc"]} for k, v in MOODS.items()],
        aspects=[{"id": a, "label": ASPECT_NAMES_AR[a]} for a in ASPECTS],
    )


# ------------------------------------------------------------ video jobs

def _run_job(job_id, name, brief, photos, aspects, voice, mood, captions):
    def progress(msg):
        JOBS[job_id]["stage"] = msg

    try:
        JOBS[job_id]["state"] = "running"
        results, stats = make_ad(
            product_name=name, brief=brief, photos=photos,
            aspects=aspects, voice=voice, mood=mood, captions=captions,
            config=load_config(), work_root=OUTPUT_DIR,
            progress_cb=progress,
        )
        videos = []
        for r in results:
            videos.append({
                "aspect": r["aspect"],
                "label": ASPECT_NAMES_AR[r["aspect"]],
                "url": f"/video/{os.path.basename(r['path'])}",
                "size_mb": r["size_mb"],
                "duration_s": r["duration_s"],
            })
        JOBS[job_id].update(state="done", videos=videos,
                            caption=stats["caption"])
    except Exception as exc:  # surfaced to the user in the UI
        JOBS[job_id].update(state="error", error=str(exc))


@app.post("/api/generate")
def generate():
    name = (request.form.get("name") or "").strip()
    brief = (request.form.get("brief") or "").strip()
    aspects = [a for a in request.form.getlist("aspects") if a in ASPECTS]
    voice = (request.form.get("voice") or "").strip() or None
    mood = request.form.get("mood", "calm")
    captions = request.form.get("captions") == "on"
    files = request.files.getlist("photos")

    if not name:
        return jsonify({"error": "اكتب اسم المنتج الأول"}), 400
    if not aspects:
        aspects = [get_brand()["default_aspect"]]
    photos = [_save_upload(f) for f in files if f and f.filename]
    if not photos:
        return jsonify({"error": "ارفع صورة المنتج على الأقل"}), 400

    job_id = uuid.uuid4().hex[:12]
    JOBS[job_id] = {"state": "queued", "stage": "في الطابور",
                    "error": None, "videos": [], "caption": None}
    threading.Thread(target=_run_job,
                     args=(job_id, name, brief, photos, aspects, voice,
                           mood, captions),
                     daemon=True).start()
    return jsonify({"job_id": job_id})


@app.get("/api/status/<job_id>")
def status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "job not found"}), 404
    return jsonify(dict(job))


@app.get("/video/<filename>")
def video(filename):
    return send_from_directory(OUTPUT_DIR, filename)


@app.get("/download/<filename>")
def download(filename):
    return send_from_directory(OUTPUT_DIR, filename, as_attachment=True)


# ------------------------------------------------------------ designs

@app.post("/api/design")
def design():
    name = (request.form.get("name") or "").strip()
    brief = (request.form.get("brief") or "").strip()
    template = request.form.get("template", "auto")
    price = (request.form.get("price") or "").strip()
    sizes = [s for s in request.form.getlist("sizes") if s in SIZES]
    photo = request.files.get("photo")

    if not name:
        return jsonify({"error": "اكتب اسم المنتج الأول"}), 400
    if not photo or not photo.filename:
        return jsonify({"error": "ارفع صورة المنتج"}), 400
    if not sizes:
        return jsonify({"error": "اختار مقاس واحد على الأقل"}), 400
    if template not in list(TEMPLATE_NAMES_AR) + ["auto"]:
        template = "auto"

    photo_path = _save_upload(photo)
    try:
        brand = get_brand()
        results = make_designs(name, brief, photo_path,
                               resolve_brand_path(brand, "logo_path"),
                               sizes, template, price, OUTPUT_DIR)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    from adgen.captions import make_caption
    images = []
    for r in results:
        base = os.path.basename(r["path"])
        images.append({
            "url": f"/download/{base}",
            "preview": f"/video/{base}",
            "label": f"{SIZE_NAMES_AR[r['size_key']]} - {TEMPLATE_NAMES_AR[r['template']]}",
        })
    zip_url = None
    if len(results) > 1:
        zip_name = f"designs-{uuid.uuid4().hex[:8]}.zip"
        with zipfile.ZipFile(os.path.join(OUTPUT_DIR, zip_name), "w",
                             zipfile.ZIP_DEFLATED) as z:
            for r in results:
                z.write(r["path"], os.path.basename(r["path"]))
        zip_url = f"/download/{zip_name}"
    return jsonify({"images": images, "zip_url": zip_url,
                    "caption": make_caption(name, brief, "design")})


# ------------------------------------------------------------ brand library

@app.get("/api/brand")
def brand_get():
    return jsonify(get_brand())


@app.post("/api/brand")
def brand_save():
    brand = get_brand()
    data = request.form
    for key in ("default_voice", "default_aspect", "default_mood"):
        if data.get(key):
            brand[key] = data[key]
    if data.get("accent"):
        brand["colors"]["accent"] = data["accent"]
    if data.get("bg"):
        brand["colors"]["bg"] = data["bg"]
    if data.get("font_bold"):
        brand["fonts"]["bold"] = data["font_bold"]
    if data.get("font_regular"):
        brand["fonts"]["regular"] = data["font_regular"]
    logo = request.files.get("logo")
    if logo and logo.filename:
        saved = _save_upload(logo)
        dest = os.path.join(PROJECT_ROOT, "assets", "logo", "logo.png")
        os.replace(saved, dest)  # one canonical logo path everywhere
        brand["logo_path"] = "assets/logo/logo.png"
    save_brand(brand)
    return jsonify({"ok": True, "brand": brand})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
