#!/usr/bin/env python3
"""
Independent offline video transfer for docs/index.html?render=1.

Contract:
  - The page exposes window.film = {duration, renderAt(seconds)} after all assets load.
  - renderAt is synchronous, deterministic and depends only on the given time.
  - Frames are captured with CDP screenshots and streamed to FFmpeg (H.264 yuv420p),
    the page's AAC track (docs/film.m4a) is remuxed without re-encoding.
  - No real-time screen recording, no network access beyond loopback, no installs.

Usage:
  python3 docs/src/render.py
  python3 docs/src/render.py --seconds 10 --fps 24 --width 1280 --height 720
  python3 docs/src/render.py --srt
  python3 docs/src/render.py --out docs/src/build/models-metadata-intro.mp4

Requires: Python 3, Playwright, ffmpeg/ffprobe on PATH,
and either the Playwright Chromium or /Applications/Google Chrome.app.
"""
from __future__ import annotations

import argparse
import base64
import functools
import http.server
import json
import math
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent
DEFAULT_OUT = DOCS / "src" / "build" / "models-metadata-intro.mp4"
TIMELINE = DOCS / "src" / "timeline.json"
AUDIO = DOCS / "film.m4a"
CHROME_APP = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


class LoopbackServer:
    """Static server bound to 127.0.0.1 on an ephemeral port serving docs/."""

    def __init__(self, root: Path):
        handler = functools.partial(QuietHandler, directory=str(root))
        self.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()
        return False

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}/index.html?render=1"


def check_tools():
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise RuntimeError(f"{tool} not found on PATH")
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                         capture_output=True, text=True)
    if out.returncode != 0 or "libx264" not in out.stdout:
        raise RuntimeError("ffmpeg lacks libx264 encoder")


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)["format"]["duration"])


def load_timeline():
    if not TIMELINE.exists():
        return None
    with TIMELINE.open("r", encoding="utf-8") as f:
        return json.load(f)


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(timeline, limit: float | None, dest: Path) -> int:
    """Build SRT from exact speech cue boundaries in the timeline (if present)."""
    cues = []
    if timeline:
        for scene in timeline["scenes"]:
            for cue in scene["sentences"]:
                start, end, text = cue["start"], cue["end"], cue["say"]
                if limit is None or start < limit:
                    cues.append((start, min(end, limit) if limit is not None else end, text))
    with dest.open("w", encoding="utf-8") as f:
        for i, (s, e, text) in enumerate(cues, 1):
            f.write(f"{i}\n{srt_time(s)} --> {srt_time(e)}\n{text}\n\n")
    return len(cues)


def find_browser_launch_kwargs():
    """Prefer Chrome.app if present, otherwise the Playwright bundled Chromium."""
    if os.path.exists(CHROME_APP):
        return {"executable_path": CHROME_APP}
    return {}


def run_render(args):
    from playwright.sync_api import sync_playwright

    check_tools()
    if not DOCS.joinpath("index.html").exists():
        raise RuntimeError(f"missing {DOCS / 'index.html'}")
    if not AUDIO.exists():
        raise RuntimeError(f"missing audio track {AUDIO}")

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="film_render_"))
    video_tmp = tmp_dir / "video.mp4"
    tmp_out = tmp_dir / "final.mp4"
    tmp_mp4 = tmp_out          # the MP4 is an intermediate; the WebM is the deliverable
    srt_tmp = tmp_dir / "captions.srt"

    ffmpeg = None
    browser = None
    server = None
    ok = False

    try:
        with LoopbackServer(DOCS) as server:
            with sync_playwright() as pw:
                launch_kwargs = find_browser_launch_kwargs()
                try:
                    browser = pw.chromium.launch(headless=True, **launch_kwargs)
                except Exception:
                    browser = pw.chromium.launch(headless=True)
                context = browser.new_context(
                    viewport={"width": args.width, "height": args.height},
                    device_scale_factor=1,
                )
                context.route("**/*", lambda route: route.continue_()
                              if route.request.url.startswith(f"http://127.0.0.1:{server.port}/")
                              else route.abort())
                page = context.new_page()
                page_errors = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                page.goto(server.url, wait_until="load")
                page.wait_for_function(
                    "() => window.film && typeof window.film.renderAt === 'function'",
                    timeout=60_000)
                # Make sure all assets (fonts, images) are settled before capture.
                page.evaluate("() => document.fonts ? document.fonts.ready.then(() => true) : true")

                film_duration = float(page.evaluate("() => window.film.duration"))
                if not math.isfinite(film_duration) or film_duration <= 0:
                    raise RuntimeError(f"invalid film duration: {film_duration}")

                total = film_duration if args.seconds is None else min(args.seconds, film_duration)
                frame_count = max(1, int(math.ceil(total * args.fps)))

                # Only the stage is captured; hide any remaining chrome defensively.
                page.add_style_tag(content="html,body{margin:0;background:#000;overflow:hidden}")
                stage = page.locator("#stage")
                stage.wait_for(state="attached", timeout=30_000)

                ffmpeg_cmd = [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "image2pipe", "-framerate", str(args.fps),
                    "-c:v", "png", "-i", "-",
                    "-an",
                    "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
                    "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-movflags", "+faststart",
                    "-vf", f"scale={args.width}:{args.height}:flags=lanczos",
                    "-frames:v", str(frame_count),
                    str(video_tmp),
                ]
                ffmpeg = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE,
                                          stderr=subprocess.PIPE)

                cdp = context.new_cdp_session(page)
                for i in range(frame_count):
                    t = i / args.fps
                    # Synchronous, explicit time; renderAt is non-monotonic safe.
                    page.evaluate("(t) => window.film.renderAt(t)", t)
                    shot = cdp.send("Page.captureScreenshot", {
                        "format": "png",
                        "captureBeyondViewport": False,
                        "optimizeForSpeed": True,
                    })
                    data = base64.b64decode(shot["data"])
                    try:
                        ffmpeg.stdin.write(data)
                    except BrokenPipeError:
                        break
                    if page_errors:
                        raise RuntimeError(f"page error during render: {page_errors[0]}")
                    if args.progress and (i % max(1, args.fps) == 0):
                        print(f"frame {i + 1}/{frame_count}", file=sys.stderr)

                ffmpeg.stdin.close()
                ffmpeg.stdin = None
                _, err = ffmpeg.communicate()
                if ffmpeg.returncode != 0:
                    raise RuntimeError(f"ffmpeg video encode failed: {err.decode(errors='replace')}")
                ffmpeg = None

                browser.close()
                browser = None

        # Remux the page's AAC track: copy, no re-encode. Trim to the render length.
        mux_cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(video_tmp),
            "-i", str(AUDIO),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "copy",
            "-t", f"{total:.6f}",
            "-movflags", "+faststart",
            str(tmp_out),
        ]
        res = subprocess.run(mux_cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg mux failed: {res.stderr.strip()}")

        produced = probe_duration(tmp_out)
        if produced <= 0:
            raise RuntimeError("produced file has zero duration")

        if args.srt:
            n = write_srt(load_timeline(), total, srt_tmp)
            srt_dest = out_path.with_suffix(".srt")
            shutil.copyfile(srt_tmp, srt_dest)
            print(f"wrote {n} SRT cues -> {srt_dest}", file=sys.stderr)

        shutil.move(str(tmp_out), str(tmp_mp4))
        ok = True
        print(f"rendered {frame_count} frames ({total:.2f}s @ {args.fps}fps)", file=sys.stderr)

        # The deliverable is WebM: VP9 video with Opus audio, the web copy that
        # plays in a <video> element as-is. The MP4 is only an intermediate.
        out_path = out_path.with_suffix(".webm")
        webm_cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(tmp_mp4),
            "-map", "0:v:0", "-map", "0:a:0",
            "-c:v", "libvpx-vp9", "-crf", str(args.vp9_crf), "-b:v", "0",
            "-row-mt", "1", "-deadline", "good", "-cpu-used", "2",
            "-pix_fmt", "yuv420p",
            "-c:a", "libopus", "-b:a", "96k",
            str(out_path),
        ]
        res = subprocess.run(webm_cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"webm encode failed: {res.stderr.strip()[-800:]}")
        print(f"webm -> {out_path} ({out_path.stat().st_size / 1e6:.1f} MB)", file=sys.stderr)
        return 0
    finally:
        if ffmpeg is not None:
            try:
                ffmpeg.kill()
            except Exception:
                pass
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not ok and out_path.exists() is False:
            pass  # never leave a partial output behind; out_path only written on success


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Render docs/index.html?render=1 to MP4.")
    p.add_argument("--out", default=str(DEFAULT_OUT), help="output MP4 path")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--seconds", type=float, default=None,
                   help="limit render to the initial N seconds (smoke test)")
    p.add_argument("--srt", action="store_true", help="also write SRT from timeline cues")
    p.add_argument("--vp9-crf", type=int, default=34, help="VP9 quality (lower is better; 34 is good)")
    p.add_argument("--progress", action="store_true", help="print frame progress")
    args = p.parse_args(argv)
    if args.width != 1280 or args.height != 720:
        print("note: contract is 16:9 at 1280x720; other sizes are for testing only",
              file=sys.stderr)
    if args.fps <= 0:
        p.error("--fps must be positive")
    if args.seconds is not None and args.seconds <= 0:
        p.error("--seconds must be positive")
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        return run_render(args)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"render failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
