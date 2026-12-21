"""YTClips - download only the segments you want from a long YouTube stream.

Paste a link, see the resolutions that video actually offers, add as many
start/end segment cards as you like, download just those parts (never the
whole 6-hour / 40 GB stream), each segment saves straight into downloads/<video title>/ on this PC.
"""
import os
import subprocess
import sys
import re
import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).parent
DATA = ROOT / "downloads"
DATA.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="YTClips")
jobs = {}          # job_id -> {status, segments:[{start,end,status,file,error}], title, url, height}
lock = threading.Lock()


def slug(text, fallback="video", limit=80):
    s = re.sub(r"[^a-zA-Z0-9]+", "_", str(text or "")).strip("_").lower()
    return s[:limit].strip("_") or fallback


def title_folder(title):
    """downloads/<video title, capped at 30 chars>/"""
    folder = DATA / slug(title, "video", 30)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def parse_time(value):
    """Accept seconds, mm:ss or hh:mm:ss."""
    if isinstance(value, (int, float)):
        return float(value)
    parts = str(value).strip().split(":")
    if not parts or len(parts) > 3:
        raise ValueError("Use hh:mm:ss")
    nums = [float(p) for p in parts]
    if any(n < 0 for n in nums) or (len(nums) > 1 and any(n > 59 for n in nums[1:])):
        raise ValueError("Minutes/seconds must be under 60")
    total = 0.0
    for n in nums:
        total = total * 60 + n
    return total


def ydl(opts):
    import yt_dlp
    return yt_dlp.YoutubeDL(opts)


@app.get("/", response_class=HTMLResponse)
def home():
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.post("/info")
def info(body: dict):
    url = str(body.get("url") or "").strip()
    if not url:
        raise HTTPException(400, "Paste a YouTube link first.")
    try:
        with ydl({"skip_download": True, "quiet": True, "no_warnings": True}) as y:
            meta = y.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(400, "Could not read this video: %s" % str(e)[-300:])
    heights = sorted({f.get("height") for f in meta.get("formats") or []
                      if f.get("height") and f.get("vcodec") not in (None, "none")}, reverse=True)
    return {"title": meta.get("title") or "", "duration": meta.get("duration") or 0,
            "channel": meta.get("channel") or meta.get("uploader") or "",
            "thumbnail": meta.get("thumbnail") or "",
            "heights": heights}


def download_segment(job_id, index):
    with lock:
        job = jobs[job_id]
        seg = job["segments"][index]
        seg["status"] = "downloading"
    from yt_dlp.utils import download_range_func
    folder = title_folder(job["title"])
    name = "%s_%ds-%ds" % (slug(job["title"], "video", 30), int(seg["start"]), int(seg["end"]))
    out = folder / (name + ".mp4")
    version = 1
    while out.exists():
        out = folder / ("%s_%d.mp4" % (name, version)); version += 1
    height = job["height"]
    fmt = ("bv*[height<=%d][ext=mp4]+ba[ext=m4a]/b[height<=%d][ext=mp4]/bv*[height<=%d]+ba/b"
           % (height, height, height)) if height else "bv*+ba/b"
    def hook(d):
        with lock:
            if seg.get("cancel") or job.get("cancel"):
                raise RuntimeError("Stopped by user")
    opts = {"format": fmt, "merge_output_format": "mp4", "quiet": True, "no_warnings": True,
            "progress_hooks": [hook], "retries": 3, "fragment_retries": 3,
            "outtmpl": str(out.with_suffix(".%(ext)s")),
            "download_ranges": download_range_func(None, [(seg["start"], seg["end"])]),
            "force_keyframes_at_cuts": False}
    try:
        for attempt in range(2):
            try:
                with ydl(opts) as y:
                    y.download([job["url"]])
                break
            except Exception:
                if attempt == 1 or seg.get("cancel") or job.get("cancel"):
                    raise
                time.sleep(3)
        found = sorted(folder.glob(out.stem + ".*"))
        found = [f for f in found if f.suffix not in (".part", ".ytdl")]
        if not found:
            raise RuntimeError("Download finished but no file was created.")
        with lock:
            seg["status"] = "done"; seg["file"] = folder.name + "/" + found[0].name
    except Exception as e:
        with lock:
            if seg.get("cancel") or job.get("cancel"):
                seg["status"] = "stopped"; seg["error"] = None
            else:
                seg["status"] = "error"; seg["error"] = re.sub(r"\x1b\[[0-9;]*m", "", str(e))[-300:]


@app.post("/download")
def download(body: dict):
    url = str(body.get("url") or "").strip()
    title = str(body.get("title") or "video")
    height = body.get("height")
    height = int(height) if height else None
    raw = body.get("segments") or []
    if not url or not raw:
        raise HTTPException(400, "Add at least one segment with start and end time.")
    segments = []
    for item in raw:
        try:
            start, end = parse_time(item["start"]), parse_time(item["end"])
        except Exception:
            raise HTTPException(400, "Segment times must be hh:mm:ss, end after start.")
        if start < 0 or end <= start:
            raise HTTPException(400, "Each segment needs end after start.")
        segments.append({"start": start, "end": end, "status": "queued", "file": None, "error": None})
    job_id = uuid.uuid4().hex
    with lock:
        jobs[job_id] = {"url": url, "title": title, "height": height,
                        "segments": segments, "created": time.time()}
    def run():
        for i in range(len(segments)):
            with lock:
                if jobs[job_id].get("cancel") or segments[i].get("cancel"):
                    segments[i]["status"] = "stopped"; continue
            download_segment(job_id, i)
    threading.Thread(target=run, daemon=True).start()
    return {"job": job_id}


@app.post("/stop/{job_id}")
def stop_all(job_id: str):
    with lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found.")
        job["cancel"] = True
        for seg in job["segments"]:
            if seg["status"] in ("queued", "downloading"):
                seg["cancel"] = True
                if seg["status"] == "queued":
                    seg["status"] = "stopped"
    return {"ok": True}


@app.post("/stop/{job_id}/{index}")
def stop_one(job_id: str, index: int):
    with lock:
        job = jobs.get(job_id)
        if not job or not 0 <= index < len(job["segments"]):
            raise HTTPException(404, "Segment not found.")
        seg = job["segments"][index]
        seg["cancel"] = True
        if seg["status"] == "queued":
            seg["status"] = "stopped"
    return {"ok": True}


@app.get("/status/{job_id}")
def status(job_id: str):
    with lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found.")
        return {"title": job["title"], "height": job["height"],
                "segments": [dict(s) for s in job["segments"]]}


@app.get("/file/{folder}/{name}")
def file(folder: str, name: str):
    p = DATA / Path(folder).name / Path(name).name
    if not p.exists():
        raise HTTPException(404, "File not found.")
    return FileResponse(p, filename=p.name)


@app.get("/download-all/{job_id}")
def download_all(job_id: str):
    """No zip and no browser re-download: every segment was already saved
    one by one into downloads/<title>/ on this PC while downloading.
    This just reports that folder and its files so the page can open it."""
    with lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(404, "Job not found.")
        files = [s["file"] for s in job["segments"] if s.get("file")]
    return {"folder": "downloads/" + slug(job["title"], "video", 30), "files": files}


@app.post("/open-folder/{folder}")
def open_folder(folder: str):
    """Open downloads/<folder>/ in the file manager (Explorer on Windows)."""
    p = DATA / Path(folder).name
    if not p.is_dir():
        raise HTTPException(404, "Folder not found.")
    opened = False
    try:
        if sys.platform.startswith("win"):
            os.startfile(p)  # noqa: S606 - local app, folder under downloads/
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        opened = True
    except Exception:
        opened = False
    return {"folder": "downloads/" + p.name, "opened": opened}


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8790, access_log=False)
