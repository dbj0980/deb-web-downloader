from flask import Flask, render_template, request, jsonify, Response, send_file
from datetime import datetime
from urllib.parse import urlparse, quote
import yt_dlp
import requests
import tempfile
import shutil
import threading
import ipaddress
import socket
import time
import re
import os

app = Flask(__name__)

# ---- Optional environment settings (set in Render -> Environment) ----
# ADMIN_PASS : Admin panel password
# PROXY_URL  : Optional residential/HTTP proxy URL
# YT_COOKIES : Optional cookies.txt content
PROXY = os.environ.get("PROXY_URL", "").strip() or None
PROXIES = {"http": PROXY, "https": PROXY} if PROXY else None
COOKIE_FILE = None
if os.environ.get("YT_COOKIES", "").strip():
    COOKIE_FILE = os.path.join(tempfile.gettempdir(), "yt_cookies.txt")
    with open(COOKIE_FILE, "w", encoding="utf-8") as f:
        f.write(os.environ["YT_COOKIES"])

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = shutil.which("ffmpeg")

SITE_CONFIG = {
    "app_title": "⚡ Deb Web Downloader",
    "badge_text": "🎬 ALL-IN-ONE VIDEO & AUDIO",
    "subtitle": "TikTok, YouTube, Instagram ও Facebook ভিডিও ও অডিও ডাউনলোডার",
    "notice": "",
    "bg_image": "",
    "theme_color": "#0284c7",
    "bg_color": "#020617",
    "admin_pass": os.environ.get("ADMIN_PASS", "8617809014"),
    "maintenance": False
}

ACTIVITY_LOGS = []
UA_WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
DL_SLOTS = threading.BoundedSemaphore(2)


def add_log(action, detail=""):
    ip = request.headers.get('X-Forwarded-For', request.remote_addr or 'Unknown').split(',')[0].strip()
    ua = request.headers.get('User-Agent', '')
    device = "Mobile" if any(x in ua for x in ["Mobile", "Android", "iPhone"]) else "PC"
    ACTIVITY_LOGS.insert(0, {
        "time": datetime.now().strftime("%d %b, %I:%M %p"),
        "ip": ip,
        "device": device,
        "action": action,
        "detail": str(detail)[:90]
    })
    if len(ACTIVITY_LOGS) > 100:
        ACTIVITY_LOGS.pop()


def is_safe_url(u):
    try:
        p = urlparse(u)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        for info in socket.getaddrinfo(p.hostname, None):
            if not ipaddress.ip_address(info[4][0]).is_global:
                return False
        return True
    except Exception:
        return False


def fix_url(u):
    if not u:
        return ""
    return f"https://www.tikwm.com{u}" if u.startswith("/") else u


def clean_err(e):
    return re.sub(r'\x1b\[[0-9;]*m', '', str(e)).replace("\n", " ")[:220]


def human_size(n):
    if not n:
        return ""
    for unit in ["B", "KB", "MB", "GB"]:
        if n < 1024 or unit == "GB":
            return f"~{n:.0f} {unit}" if unit in ("B", "KB") else f"~{n:.1f} {unit}"
        n /= 1024


def base_opts():
    o = {
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "noplaylist": True,
        "js_runtimes": {"deno": {}, "node": {}}
    }
    if PROXY:
        o["proxy"] = PROXY
    if COOKIE_FILE:
        o["cookiefile"] = COOKIE_FILE
    if FFMPEG:
        o["ffmpeg_location"] = FFMPEG
    return o


class FileStream:
    def __init__(self, path, cleanup):
        self.f = open(path, "rb")
        self.cleanup = cleanup

    def __iter__(self):
        return self

    def __next__(self):
        chunk = self.f.read(262144)
        if not chunk:
            raise StopIteration
        return chunk

    def close(self):
        try:
            self.f.close()
        finally:
            self.cleanup()


MANIFEST_JSON = """{
  "name": "Deb Web Downloader",
  "short_name": "DebDownloader",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#020617",
  "theme_color": "#0284c7",
  "icons": [{"src": "https://cdn-icons-png.flaticon.com/512/724/724933.png", "sizes": "512x512", "type": "image/png"}],
  "share_target": {"action": "/", "method": "GET", "params": {"title": "title", "text": "text", "url": "url"}}
}"""


@app.route('/')
def home():
    add_log("Page Visit", "Opened Downloader")
    return render_template('index.html', cfg=SITE_CONFIG)


@app.route('/manifest.json')
def manifest():
    return Response(MANIFEST_JSON, mimetype='application/manifest+json')


@app.route('/sw.js')
def sw():
    return Response("self.addEventListener('fetch', function(e) {});", mimetype='application/javascript')


@app.route('/healthz')
def healthz():
    return "ok"


@app.route('/diag')
def diag():
    return jsonify({
        "yt_dlp": yt_dlp.version.__version__,
        "ffmpeg": bool(FFMPEG),
        "deno": bool(shutil.which("deno")),
        "node": bool(shutil.which("node")),
        "proxy": bool(PROXY),
        "cookies": bool(COOKIE_FILE)
    })


@app.route('/proxy_img')
def proxy_img():
    img_url = request.args.get('url', '')
    if not is_safe_url(img_url):
        return "", 400
    headers = {'User-Agent': UA_WEB, 'Referer': 'https://www.tiktok.com/'}
    try:
        r = requests.get(img_url, headers=headers, proxies=PROXIES, timeout=10)
        ctype = r.headers.get('Content-Type', 'image/jpeg')
        if r.status_code == 200 and r.content and ctype.startswith('image'):
            return Response(r.content, content_type=ctype, headers={'Cache-Control': 'public, max-age=3600'})
    except Exception:
        pass
    return "", 404


def tikwm_info(url):
    try:
        resp = requests.get(
            "https://www.tikwm.com/api/",
            params={"url": url, "hd": 1},
            headers={"User-Agent": UA_WEB},
            proxies=PROXIES,
            timeout=10
        )
        r = resp.json()
        if r.get("code") == 0 and r.get("data"):
            return r["data"], "ok"
        return None, f"tikwm code={r.get('code')} msg={str(r.get('msg'))[:50]}"
    except Exception as e:
        return None, f"tikwm {type(e).__name__}"


def fetch_tiktok_formats(url):
    d, note = tikwm_info(url)
    if d:
        fm = []
        if d.get("hdplay"):
            fm.append({'type': 'mp4', 'label': '1080p HD (No Watermark)', 'size': 'HD MP4', 'url': fix_url(d["hdplay"]), 'orig': url, 'q': '1080'})
        if d.get("play"):
            fm.append({'type': 'mp4', 'label': '720p (No Watermark)', 'size': 'MP4', 'url': fix_url(d["play"]), 'orig': url, 'q': '720'})
        if d.get("music"):
            fm.append({'type': 'mp3', 'label': 'MP3 অডিও (অরিজিনাল সাউন্ড)', 'size': 'Audio', 'url': fix_url(d["music"]), 'orig': url, 'q': 'audio'})
        if fm:
            cover = d.get("cover", "")
            thumb = ('/proxy_img?url=' + requests.utils.quote(fix_url(cover))) if cover else ''
            return {
                'title': d.get('title') or 'TikTok_Video',
                'duration': d.get('duration'),
                'thumbnail': thumb,
                'formats': fm
            }
    return None


def fetch_via_cobalt(url, deadline):
    instances = [
        "https://api.cobalt.tools/",
        "https://cobalt-api.kwiatekmiki.com/",
        "https://cobalt.api.timelessnesses.me/",
        "https://co.wuk.sh/api/json"
    ]
    headers = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": UA_WEB}
    for api_url in instances:
        if time.time() > deadline - 3:
            break
        formats, title = [], "Debjit_Media"
        try:
            qualities = ["1080", "720", "480", "360"] if "youtu" in url else ["720"]
            any_ok = False
            for q in qualities:
                if time.time() > deadline - 2:
                    break
                res = requests.post(
                    api_url,
                    json={"url": url, "videoQuality": q, "filenameStyle": "basic"},
                    headers=headers,
                    proxies=PROXIES,
                    timeout=6
                )
                if res.status_code == 200:
                    any_ok = True
                    data = res.json()
                    if data.get("url") and data.get("status") in ["tunnel", "redirect", "stream", "picker"]:
                        if data.get("filename"):
                            title = data["filename"].rsplit('.', 1)[0]
                        lbl = f"{q}p HD MP4" if int(q) >= 720 else f"{q}p MP4"
                        if not any(f['label'] == lbl for f in formats):
                            formats.append({'type': 'mp4', 'label': lbl, 'size': 'MP4', 'url': data["url"], 'orig': url, 'q': q})
            if not any_ok:
                continue
            aud = requests.post(
                api_url,
                json={"url": url, "downloadMode": "audio", "audioFormat": "mp3"},
                headers=headers,
                proxies=PROXIES,
                timeout=6
            )
            if aud.status_code == 200 and aud.json().get("url"):
                formats.append({'type': 'mp3', 'label': 'MP3 অডিও (192 kbps)', 'size': 'Audio', 'url': aud.json()["url"], 'orig': url, 'q': 'audio'})
            if formats:
                return {'title': title, 'thumbnail': '', 'formats': formats}
        except Exception:
            continue
    return None


@app.route('/get_formats', methods=['POST'])
def get_formats():
    if SITE_CONFIG["maintenance"]:
        return jsonify({'error': '⚠️ ওয়েবসাইটটি এখন রক্ষণাবেক্ষণের জন্য সাময়িকভাবে বন্ধ আছে।'}), 503

    raw_text = (request.json or {}).get('url', '').strip()
    match = re.search(r'https?://[^\s]+', raw_text)
    if not match:
        return jsonify({'error': '⚠️ সঠিক ভিডিও লিঙ্ক দিন!'}), 400

    url = match.group(0)
    if not is_safe_url(url):
        return jsonify({'error': '⚠️ অবৈধ লিঙ্ক দিন!'}), 400

    add_log("Check Link", url)
    deadline = time.time() + 45

    if "tiktok.com" in url:
        tt_data = fetch_tiktok_formats(url)
        if tt_data:
            return jsonify(tt_data)

    info = None
    last_msg = ""
    clients = ['android_vr', 'android', 'ios', 'tv_embedded', 'mweb'] if ('youtu' in url) else ['android', 'web']
    for cl in clients:
        if time.time() > deadline - 15:
            break
        opts = base_opts()
        opts["skip_download"] = True
        opts["extractor_args"] = {'youtube': {'player_client': [cl]}}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                extracted = ydl.extract_info(url, download=False)
            if extracted and extracted.get("entries"):
                extracted = next((e for e in extracted["entries"] if e), extracted)
            if extracted:
                info = extracted
                break
        except Exception as e:
            last_msg = clean_err(e)
            print(f"[get_formats yt-dlp {cl}]", type(e).__name__, last_msg[:120], flush=True)

    if info:
        fmts = info.get("formats") or []
        video_f = [f for f in fmts if f.get("height") and f.get("vcodec") not in (None, "none")]
        audio_sz = max([
            f.get("filesize") or f.get("filesize_approx") or 0
            for f in fmts if f.get("vcodec") in (None, "none") and f.get("acodec") not in (None, "none")
        ] or [0])
        out = []
        for h in sorted({f["height"] for f in video_f}, reverse=True):
            if h < 144:
                continue
            same = [f for f in video_f if f["height"] == h]
            w = max([f.get("width") or 0 for f in same] or [0])
            short = min(h, w) if w else h
            vs = max([f.get("filesize") or f.get("filesize_approx") or 0 for f in same] or [0])
            has_audio = any(f.get("acodec") not in (None, "none") for f in same)
            total = vs + (0 if has_audio else audio_sz) if vs else 0
            lbl = f"{short}p MP4"
            if any(o['label'] == lbl for o in out):
                continue
            out.append({'type': 'mp4', 'label': lbl, 'size': human_size(total), 'url': url, 'orig': url, 'q': str(h)})
        if not out:
            out.append({'type': 'mp4', 'label': 'Best Quality MP4', 'size': '', 'url': url, 'orig': url, 'q': '0'})
        if FFMPEG:
            out.append({'type': 'mp3', 'label': 'MP3 অডিও (192 kbps)', 'size': '', 'url': url, 'orig': url, 'q': 'audio'})
        out.append({'type': 'm4a', 'label': 'M4A অডিও (অরিজিনাল কোয়ালিটি)', 'size': '', 'url': url, 'orig': url, 'q': 'audio'})
        return jsonify({
            'title': info.get('title') or 'Media',
            'duration': info.get('duration'),
            'thumbnail': info.get('thumbnail') or '',
            'formats': out
        })

    cobalt_data = fetch_via_cobalt(url, deadline)
    if cobalt_data:
        return jsonify(cobalt_data)

    return jsonify({
        'title': 'Social_Media_Video',
        'thumbnail': '',
        'formats': [
            {'type': 'mp4', 'label': '1080p MP4', 'size': 'MP4', 'url': url, 'orig': url, 'q': '1080'},
            {'type': 'mp4', 'label': '720p MP4', 'size': 'MP4', 'url': url, 'orig': url, 'q': '720'},
            {'type': 'mp4', 'label': '480p MP4', 'size': 'MP4', 'url': url, 'orig': url, 'q': '480'},
            {'type': 'mp3', 'label': 'MP3 অডিও (192 kbps)', 'size': 'Audio', 'url': url, 'orig': url, 'q': 'audio'},
            {'type': 'm4a', 'label': 'M4A অডিও (অরিজিনাল কোয়ালিটি)', 'size': 'Audio', 'url': url, 'orig': url, 'q': 'audio'}
        ]
    })


@app.route('/download')
def download():
    media_url = request.args.get('url', '')
    orig_url = request.args.get('orig', '') or media_url
    req_type = request.args.get('type', 'mp4')
    quality = request.args.get('q', '720')
    raw_title = request.args.get('title', 'debjit_media')
    add_log(f"Download {req_type.upper()} {quality}", raw_title)

    if not is_safe_url(orig_url) or (media_url and not is_safe_url(media_url)):
        return "⚠️ অবৈধ লিঙ্ক।", 400

    safe_title = "".join(c for c in raw_title if c.isalnum() or c in (' ', '-', '_')).strip()[:50] or "debjit_media"

    is_page_url = media_url == orig_url or any(d in media_url for d in [
        "youtube.com", "youtu.be", "facebook.com", "fb.watch",
        "instagram.com", "tiktok.com/@", "vm.tiktok.com"
    ])
    if media_url and not is_page_url:
        try:
            r = requests.get(
                media_url,
                headers={'User-Agent': UA_WEB, 'Referer': 'https://www.tiktok.com/'},
                stream=True,
                proxies=PROXIES,
                timeout=15
            )
            ctype = r.headers.get('Content-Type', '').lower()
            clen = int(r.headers.get('Content-Length', 0) or 0)
            if r.status_code in (200, 206) and any(x in ctype for x in ("video", "audio", "octet-stream")) and (clen == 0 or clen > 10000):
                ext, mime = ("mp3", "audio/mpeg") if req_type in ("mp3", "m4a") else ("mp4", "video/mp4")
                hd = {'Content-Disposition': f'attachment; filename="{safe_title}.{ext}"'}
                if clen > 0:
                    hd['Content-Length'] = str(clen)
                return Response(r.iter_content(chunk_size=262144), content_type=mime, headers=hd)
            r.close()
        except Exception:
            pass

    if not DL_SLOTS.acquire(blocking=False):
        return "⏳ সার্ভার এখন ব্যস্ত (২টা ডাউনলোড চলছে)। ১ মিনিট পরে আবার চেষ্টা করুন।", 429

    tmp_dir = tempfile.mkdtemp()
    released = {"v": False}

    def cleanup():
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if not released["v"]:
            released["v"] = True
            DL_SLOTS.release()

    try:
        opts = base_opts()
        opts.update({
            "outtmpl": os.path.join(tmp_dir, "media.%(ext)s"),
            "noprogress": True,
            "max_filesize": 800 * 1024 * 1024,
            "extractor_args": {'youtube': {'player_client': ['android_vr', 'android', 'ios', 'tv_embedded', 'mweb']}}
        })
        if req_type == "mp3" and FFMPEG:
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
        elif req_type in ("mp3", "m4a"):
            opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"
        else:
            flt = f"[height<={int(quality)}]" if quality.isdigit() and int(quality) > 0 else ""
            if FFMPEG:
                opts["format"] = f"bestvideo{flt}[ext=mp4]+bestaudio[ext=m4a]/bestvideo{flt}+bestaudio/best{flt}/best"
                opts["merge_output_format"] = "mp4"
            else:
                opts["format"] = f"best{flt}[ext=mp4]/best{flt}/best"

        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([orig_url])

        files = [f for f in os.listdir(tmp_dir) if not f.endswith((".part", ".ytdl"))]
        if not files:
            raise RuntimeError("no output file")
        fpath = os.path.join(tmp_dir, files[0])
        ext = files[0].rsplit('.', 1)[-1].lower()
        mimes = {"mp4": "video/mp4", "mp3": "audio/mpeg", "m4a": "audio/mp4", "webm": "video/webm"}
        ascii_name = (safe_title.encode("ascii", "ignore").decode().strip() or "download") + "." + ext
        cd = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe_title + '.' + ext)}"
        return Response(
            FileStream(fpath, cleanup),
            content_type=mimes.get(ext, "application/octet-stream"),
            headers={"Content-Disposition": cd, "Content-Length": str(os.path.getsize(fpath))}
        )
    except Exception as e:
        cleanup()
        print("[download fail]", orig_url, "|", clean_err(e), flush=True)
        return "⚠️ ডাউনলোড করা যাচ্ছে না: " + clean_err(e)[:150], 400


@app.route('/api/admin/data', methods=['POST'])
def admin_data():
    pw = (request.json or {}).get('password', '').strip()
    if pw != SITE_CONFIG["admin_pass"]:
        return jsonify({"ok": False, "error": "❌ ভুল অ্যাডমিন পাসওয়ার্ড!"}), 403
    return jsonify({"ok": True, "config": SITE_CONFIG, "logs": ACTIVITY_LOGS})


@app.route('/api/admin/update', methods=['POST'])
def admin_update():
    data = request.json or {}
    if data.get('password') != SITE_CONFIG["admin_pass"]:
        return jsonify({"ok": False, "error": "Unauthorized"}), 403
    new_cfg = data.get('config', {})
    for k in ["app_title", "badge_text", "subtitle", "notice", "bg_image", "theme_color", "bg_color", "admin_pass"]:
        if k in new_cfg:
            val = str(new_cfg.get(k, "")).strip()
            if val != "" or k in ["notice", "bg_image"]:
                SITE_CONFIG[k] = val
    if "maintenance" in new_cfg:
        SITE_CONFIG["maintenance"] = bool(new_cfg["maintenance"])
    add_log("Admin Update", "Updated site settings")
    return jsonify({"ok": True, "config": SITE_CONFIG})


@app.route('/api/admin/clear_logs', methods=['POST'])
def clear_logs():
    if (request.json or {}).get('password') != SITE_CONFIG["admin_pass"]:
        return jsonify({"ok": False}), 403
    ACTIVITY_LOGS.clear()
    return jsonify({"ok": True})


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
