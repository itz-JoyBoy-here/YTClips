# YTClips

Download only the segments you want from a long YouTube stream — never the
whole 6-hour / 40 GB file.

## Run (Windows)

```powershell
cd D:\YTClips
.\run.ps1
```

Opens http://127.0.0.1:8790/ . Needs Python (`py`) and FFmpeg on PATH.

## Use

1. Paste a YouTube link, press **Check video**.
2. Resolution options show only what that video actually offers
   (1080p, 1440p, 2160p/4K when available). Default 1080p.
3. Press **＋ Add segment** as many times as you want; each card has
   Start and End (hh:mm:ss).
4. **Start downloading** — only those parts download, one by one.
5. Each finished segment is saved straight into `downloads/<video-title>/`
   (title capped at 30 characters) and shows **✓ Saved — open folder**.
   **Download all** opens that same folder with every segment in it —
   no zip and no duplicate copies in the browser's Downloads folder.
6. Add more segments anytime and download again.

Files land in `downloads/<video-title>/`, named from the video title and times.
