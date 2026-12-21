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
5. Each finished segment gets its own **Download segment** button,
   plus **Download all (zip)**.
6. Add more segments anytime and download again.

Files land in `downloads/<video-title>/`, named from the video title and times.
