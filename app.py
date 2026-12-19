# -*- coding: utf-8 -*-
"""
Akasbi LowerThirds — AI lower thirds for conferences in OBS.

  * Reads the event programme (multi-page PDF and/or images) or poster and builds the
    speaker list: name, title/affiliation, talk title, time  (Google Gemini, free tier)
  * Fallback: reads the name card (présentoir / table tent) in front of the speaker on the
    current camera shot and suggests the name — the operator confirms with one click
  * Animated lower-third overlay (OBS Browser Source), Arabic RTL / Latin LTR aware

Author : Mouhssine Akasbi
License: MIT
"""
import base64
import io
import os
import sys
import threading
import time
import webbrowser

from flask import Flask, jsonify, render_template, request

import akasbi_core as core
from akasbi_core import log

APP_NAME = "Akasbi LowerThirds"
VERSION = "1.0.0"
PORT = int(os.environ.get("AKASBI_LT_PORT", 8766))
BASE = os.path.dirname(os.path.abspath(__file__))
SOURCE_NAME = "Akasbi LowerThirds"

DEFAULTS = {
    "ui_lang": "ar",
    "obs": {"host": "localhost", "port": 4455, "password": ""},
    "gemini": {"api_key": "", "model": ""},
    "speakers": [],
    "seconds": 10,          # 0 = stay until hidden
    "auto_detect": True,    # read name cards automatically
    "only_live": True,      # …only while streaming/recording (saves the free quota)
    "position": "auto",     # auto (RTL right / LTR left) | left | right
    "colors": {"main": "#0f4d3a", "accent": "#c9a44c", "text": "#ffffff"},
}


def _legacy(data):
    """One-time import from the earlier 'BathMulti' prototype, if present."""
    import json
    old = os.path.join(os.path.dirname(BASE), "BathMulti", "config.json")
    with open(old, encoding="utf-8") as f:
        o = json.load(f)
    for k in ("obs", "gemini"):
        if k in o:
            data[k] = o[k]
    ev = o.get("event", {})
    data["speakers"] = ev.get("speakers", [])
    data["seconds"] = ev.get("lt_seconds", 10)
    if ev.get("colors"):
        data["colors"] = ev["colors"]


CFG = core.Config(os.path.join(BASE, "config.json"), DEFAULTS, _legacy)
OBS = core.OBS(lambda: CFG.load()["obs"])
app = Flask(__name__)
core.protect(app, PORT)

LT = {"visible": False, "name": "", "role": "", "talk": "", "seq": 0, "hide_at": 0, "index": None}
SUG = {"index": None, "name": "", "read": "", "busy": False, "scene": "", "thumb": None,
       "last_ai": 0, "pause_until": 0, "state": "off"}

# ------------------------------------------------------------------ prompts
PROGRAM_PROMPT = """These are the pages of a conference / seminar programme (possibly several pages,
images or PDF, possibly several days and sessions). Read ALL pages and list every speaker in programme
order, including session chairs, moderators and opening speeches.
For each speaker give:
- name: full name exactly as written, with the title (Dr., Pr., د.، ذ.) and in the original script
- role: title and/or affiliation as written (or "Session chair" / «رئيس الجلسة» in the programme's language)
- talk: the talk title as written (empty if none)
- time: time or session if shown (empty if none)
If the same person has several talks, list them once per talk. Never invent anything.
If you find no speaker, return an empty list.
Answer with JSON only: {"speakers": [{"name": "", "role": "", "talk": "", "time": ""}]}"""

VIDEO_PROMPT = """These are frames taken at different moments of a recorded conference.
Read every name card (présentoir / table tent) in front of the speakers and any name or title written
on screen. Return the distinct speakers, names exactly as written on the cards (original script).
Do not invent unreadable names.
Answer with JSON only: {"speakers": [{"name": "", "role": "", "talk": "", "time": ""}]}"""


def identify_prompt(speakers):
    lst = "\n".join(f"{i}: {s['name']}" for i, s in enumerate(speakers)) or "(empty list)"
    return f"""This is a frame from a live conference stream. Find the name card (présentoir / table tent)
in front of the person in the centre of the shot and read the name written on it.
Then match it against this list (index: name):
{lst}
If several cards are visible, choose the card of the person closest to the camera / in the centre.
Answer with JSON only:
{{"read": "text read on the card, or empty", "index": matching index or null, "confidence": 0 to 1}}"""


# ------------------------------------------------------------------ OBS frames
def program_scene():
    r = OBS.get_current_program_scene()
    return getattr(r, "current_program_scene_name", None) or getattr(r, "scene_name", "")


def frame(source, w, h, q=70):
    r = OBS.get_source_screenshot(source, "jpg", w, h, q)
    return base64.b64decode(r.image_data.split(",", 1)[-1])


def diff(a, b):
    try:
        from PIL import Image, ImageChops, ImageStat
        ia = Image.open(io.BytesIO(a)).convert("L").resize((64, 36))
        ib = Image.open(io.BytesIO(b)).convert("L").resize((64, 36))
        return ImageStat.Stat(ImageChops.difference(ia, ib)).mean[0]
    except Exception:
        return 0


def obs_active():
    try:
        return bool(OBS.get_stream_status().output_active or OBS.get_record_status().output_active)
    except Exception:
        return False


# ------------------------------------------------------------------ detection
def detect_once(force=False):
    cfg = CFG.load()
    scene = program_scene()
    small = frame(scene, 160, 90, 50)
    changed = force or scene != SUG["scene"] or (SUG["thumb"] is not None and diff(small, SUG["thumb"]) > 18)
    SUG["scene"], SUG["thumb"] = scene, small
    if not changed or (not force and time.time() - SUG["last_ai"] < 8):
        return
    time.sleep(1.2)  # let the shot settle
    big = frame(scene, 960, 540, 70)
    SUG["busy"], SUG["last_ai"] = True, time.time()
    try:
        sp = cfg["speakers"]
        r = core.gemini(cfg["gemini"]["api_key"], [big], identify_prompt(sp), cfg["gemini"].get("model"))
    finally:
        SUG["busy"] = False
    read = (r.get("read") or "").strip()
    try:
        idx = int(r["index"]) if r.get("index") is not None else None
    except Exception:
        idx = None
    if idx is not None and 0 <= idx < len(sp):
        name = sp[idx]["name"]
    elif read:
        idx, name = -1, read          # readable but unknown -> suggest as a new speaker
    else:
        log("LowerThirds: no readable name card")
        return
    if LT["visible"] and LT["name"] == name:
        return
    SUG.update(index=idx, name=name, read=read)
    log(f"LowerThirds: suggestion → {name}" + (" (new)" if idx == -1 else ""))


def detector_loop():
    while True:
        try:
            cfg = CFG.load()
            if time.time() < SUG["pause_until"]:
                SUG["state"] = "paused"
            elif not cfg.get("auto_detect"):
                SUG["state"] = "off"
            elif not cfg["gemini"].get("api_key"):
                SUG["state"] = "nokey"
            elif cfg.get("only_live") and not obs_active():
                SUG["state"] = "waiting"
            else:
                SUG["state"] = "on"
                detect_once()
        except core.AIError as e:
            if e.quota:
                SUG["pause_until"] = time.time() + 600
                log("LowerThirds: Gemini quota reached → auto-detect paused 10 min")
            else:
                log(f"LowerThirds: {e}")
        except Exception as e:
            SUG["state"] = "error"
            log(f"LowerThirds: {str(e)[:120]}")
        if LT["visible"] and LT["hide_at"] and time.time() > LT["hide_at"]:
            LT.update(visible=False, seq=LT["seq"] + 1)
        time.sleep(2)


def show(sp, index=None):
    secs = int(CFG.load().get("seconds", 10) or 0)
    LT.update(visible=True, name=sp.get("name", ""), role=sp.get("role", ""), talk=sp.get("talk", ""),
              index=index, seq=LT["seq"] + 1, hide_at=time.time() + secs if secs > 0 else 0)
    SUG.update(index=None, name="", read="")
    log(f"LowerThirds: on air → {LT['name']}")


def clean_list(res):
    out = []
    for s in res.get("speakers", []):
        n = (s.get("name") or "").strip()
        if n:
            out.append({"name": n, "role": (s.get("role") or "").strip(),
                        "talk": (s.get("talk") or "").strip(), "time": (s.get("time") or "").strip()})
    return out


# ------------------------------------------------------------------ routes
@app.route("/")
def index():
    return render_template("index.html", version=VERSION, author=core.AUTHOR, port=PORT)


@app.route("/lower")
def lower():
    return render_template("lower.html")


@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    if request.method == "GET":
        return jsonify(CFG.load())
    cfg = CFG.load()
    body = request.get_json() or {}
    for k in DEFAULTS:
        if k in body:
            cfg[k] = body[k]
    CFG.save(cfg)
    return jsonify(ok=True)


@app.route("/api/lang", methods=["POST"])
def api_lang():
    cfg = CFG.load()
    cfg["ui_lang"] = (request.get_json() or {}).get("lang", "ar")
    CFG.save(cfg)
    return jsonify(ok=True)


@app.route("/api/state")
def api_state():
    cfg = CFG.load()
    return jsonify(dict(LT, colors=cfg["colors"], position=cfg.get("position", "auto")))


@app.route("/api/status")
def api_status():
    cfg = CFG.load()
    return jsonify(boot=core.BOOT_ID, obs=OBS.status(), lt=LT,
                   suggestion={k: SUG[k] for k in ("index", "name", "read", "busy")},
                   detector=SUG["state"], speakers=cfg["speakers"], log=list(core.LOG)[-80:])


@app.route("/api/speakers/from_files", methods=["POST"])
def api_from_files():
    """Programme or poster: one or many files (PDF and/or images) in a single AI request."""
    files = request.files.getlist("files")
    if not files:
        return jsonify(ok=False, msg="no file")
    cfg = CFG.load()
    try:
        parts = []
        for f in files:
            data = f.read()
            if (f.filename or "").lower().endswith(".pdf") or f.mimetype == "application/pdf":
                parts += core.pdf_parts(data)
            else:
                parts.append(core.shrink_image(data, f.mimetype or "image/jpeg", 1800))
        log(f"LowerThirds: reading programme ({len(files)} file(s))…")
        sp = clean_list(core.gemini(cfg["gemini"]["api_key"], parts, PROGRAM_PROMPT, cfg["gemini"].get("model")))
    except Exception as e:
        sp, err = [], str(e)
    else:
        err = ""
    if not sp:
        cfg["auto_detect"] = True
        CFG.save(cfg)
        log("LowerThirds: programme not readable → name-card recognition switched on")
        return jsonify(ok=False, fallback=True, error=err[:160])
    cfg["speakers"] = sp
    CFG.save(cfg)
    log(f"LowerThirds: {len(sp)} speaker(s) from the programme ✓")
    return jsonify(ok=True, speakers=sp)


@app.route("/api/speakers/from_video", methods=["POST"])
def api_from_video():
    """Sample frames of a media source (e.g. an old recording) and read the name cards."""
    body = request.get_json() or {}
    media = body.get("media", "")
    n = int(body.get("samples", 6))
    cfg = CFG.load()
    try:
        dur = OBS.get_media_input_status(media).media_duration or 0
        shots = []
        for k in range(n):
            OBS.set_media_input_cursor(media, int(dur * (k + 0.5) / n))
            time.sleep(1.5)
            shots.append(frame(media, 768, 432, 65))
        sp = clean_list(core.gemini(cfg["gemini"]["api_key"], shots, VIDEO_PROMPT, cfg["gemini"].get("model")))
        cfg["speakers"] = sp
        CFG.save(cfg)
        return jsonify(ok=True, speakers=sp)
    except Exception as e:
        return jsonify(ok=False, error=str(e)[:160])


@app.route("/api/media")
def api_media():
    try:
        return jsonify(ok=True, media=[i["inputName"] for i in OBS.get_input_list().inputs
                                       if i.get("inputKind") in ("ffmpeg_source", "vlc_source")])
    except Exception as e:
        return jsonify(ok=False, media=[], error=str(e))


@app.route("/api/show", methods=["POST"])
def api_show():
    body = request.get_json() or {}
    cfg = CFG.load()
    sp = cfg["speakers"]
    if body.get("suggested") and SUG["index"] == -1 and SUG["name"]:
        new = {"name": SUG["name"], "role": "", "talk": "", "time": ""}
        sp.append(new)
        CFG.save(cfg)
        show(new, len(sp) - 1)
    elif body.get("suggested") and SUG["index"] is not None and 0 <= SUG["index"] < len(sp):
        show(sp[SUG["index"]], SUG["index"])
    elif body.get("next"):
        i = 0 if LT["index"] is None else LT["index"] + 1
        if 0 <= i < len(sp):
            show(sp[i], i)
    elif body.get("index") is not None and 0 <= int(body["index"]) < len(sp):
        show(sp[int(body["index"])], int(body["index"]))
    elif body.get("name"):
        show(body)
    return jsonify(ok=True)


@app.route("/api/hide", methods=["POST"])
def api_hide():
    LT.update(visible=False, seq=LT["seq"] + 1)
    return jsonify(ok=True)


@app.route("/api/dismiss", methods=["POST"])
def api_dismiss():
    SUG.update(index=None, name="", read="")
    return jsonify(ok=True)


@app.route("/api/detect", methods=["POST"])
def api_detect():
    try:
        detect_once(force=True)
        return jsonify(ok=True, name=SUG["name"])
    except Exception as e:
        return jsonify(ok=False, error=str(e)[:160])


@app.route("/api/install", methods=["POST"])
def api_install():
    """Add the overlay (Browser Source) to every scene."""
    url = f"http://127.0.0.1:{PORT}/lower"
    scenes = [s["sceneName"] for s in OBS.get_scene_list().scenes]
    existing = [i["inputName"] for i in OBS.get_input_list().inputs]
    # a source created by the earlier prototype is re-used (renamed + re-pointed), not duplicated
    for legacy in ("BathMulti Lower Third",):
        if legacy in existing and SOURCE_NAME not in existing:
            try:
                OBS.set_input_settings(legacy, {"url": url}, True)
                OBS.set_input_name(legacy, SOURCE_NAME)
                existing.append(SOURCE_NAME)
                log(f"LowerThirds: '{legacy}' → '{SOURCE_NAME}'")
            except Exception as e:
                log(f"LowerThirds: {e}")
    added = 0
    for sc in scenes:
        try:
            if SOURCE_NAME not in existing:
                OBS.create_input(sc, SOURCE_NAME, "browser_source",
                                 {"url": url, "width": 1920, "height": 1080}, True)
                existing.append(SOURCE_NAME)
                added += 1
                continue
            try:
                OBS.get_scene_item_id(sc, SOURCE_NAME)
            except Exception:
                OBS.create_scene_item(sc, SOURCE_NAME, True)
                added += 1
        except Exception as e:
            log(f"LowerThirds: {sc}: {e}")
    log(f"LowerThirds: overlay added to {added} scene(s)")
    return jsonify(ok=True, added=added)


@app.route("/api/test", methods=["POST"])
def api_test():
    try:
        return jsonify(ok=True, msg=f"OBS {OBS.get_version().obs_version} ✓")
    except Exception as e:
        return jsonify(ok=False, msg=f"OBS: {e}")


if __name__ == "__main__":
    CFG.load()
    threading.Thread(target=detector_loop, daemon=True).start()
    log(f"{APP_NAME} {VERSION} — http://127.0.0.1:{PORT}  ({core.AUTHOR})")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)
