from flask import Flask, render_template, request, jsonify, Response, send_file
from datetime import datetime
from urllib.parse import urlparse
import yt_dlp
import requests
import tempfile
import ipaddress
import socket
import time
import re
import os

app = Flask(__name__)

# পাসওয়ার্ড: Render-এর Environment Variables-এ TT_PASS ও ADMIN_PASS দিলে সেগুলোই কাজ করবে।
# না দিলে নিচের পুরোনো ডিফল্ট চলবে (কিন্তু কোডে লেখা থাকলে GitHub-এ সবাই দেখতে পায়!)
SITE_CONFIG = {
    "app_title": "⚡ Deb Web Downloader",
    "badge_text": "👑 WITH AI TIKTOK PRIME",
    "subtitle": "TikTok, YouTube, Instagram ও Facebook ভিডিও ডাউনলোডার",
    "notice": "",
    "bg_image": "",
    "theme_color": "#0284c7",
    "bg_color": "#020617",
    "tt_pass": os.environ.get("TT_PASS", "DEBJIT@"),
    "admin_pass": os.environ.get("ADMIN_PASS", "8617809014"),
    "tt_enabled": True,
    "maintenance": False
}

ACTIVITY_LOGS = []
UA_WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"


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
    """শুধু পাবলিক http/https লিঙ্ক অনুমোদন (সার্ভারের ভেতরের ঠিকানায় ঢোকা আটকাতে)।"""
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


def format_tikwm_video(v, fallback_title="AI TikTok Video"):
    sd = fix_url(v.get("play"))
    if not sd:
        return None
    author_obj = v.get("author") or {}
    vid_id = str(v.get("video_id") or v.get("id") or "")
    uid = author_obj.get("unique_id") or ""
    orig_tt = f"https://www.tiktok.com/@{uid}/video/{vid_id}" if (uid and vid_id) else sd
    return {
        "id": vid_id,
        "title": v.get("title") or fallback_title,
        "author": author_obj.get("nickname") or "AI Creator",
        "unique_id": uid,
        "avatar": fix_url(author_obj.get("avatar")),
        "cover": fix_url(v.get("cover") or v.get("origin_cover")),
        "play": sd,
        "hdplay": fix_url(v.get("hdplay") or sd),
        "music": fix_url(v.get("music")),
        "orig": orig_tt,
        "source": "tiktok"
    }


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
    add_log("Page Visit", "Opened Website")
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


@app.route('/api/verify_tt', methods=['POST'])
def verify_tt():
    pw = (request.json or {}).get('password', '').strip()
    if not SITE_CONFIG["tt_enabled"]:
        return jsonify({"ok": False, "error": "TikTok Prime সাময়িকভাবে বন্ধ আছে!"})
    if pw == SITE_CONFIG["tt_pass"]:
        add_log("AI TikTok Unlocked", "Accessed AI TikTok Prime")
        return jsonify({"ok": True})
    add_log("Failed TikTok Login", "Wrong password attempt")
    return jsonify({"ok": False, "error": "❌ ভুল পাসওয়ার্ড!"})


# ---------- TikWM হেল্পার (ফ্রি API: সেকেন্ডে ১টা রিকোয়েস্ট, তাই লিমিট ধরলে থেমে আবার চেষ্টা) ----------
def tikwm_call(method, path, deadline, **kw):
    """TikWM কল করে (data, debug_text) ফেরত দেয়। রেট-লিমিট হলে ১ বার রিট্রাই।"""
    last = ""
    for attempt in range(2):
        left = deadline - time.time()
        if left < 2:
            return None, last or "time budget over"
        try:
            kw["timeout"] = min(8, left)
            resp = requests.request(method, "https://www.tikwm.com" + path, **kw)
            try:
                r = resp.json()
            except ValueError:
                body = (resp.text or "").strip().replace("\n", " ")[:80]
                return None, f"http={resp.status_code} non-JSON len={len(resp.content)} body='{body}'"
            last = f"http={resp.status_code} code={r.get('code')} msg={str(r.get('msg'))[:50]}"
            if r.get("code") == 0:
                return r.get("data"), last
            if "limit" in str(r.get("msg", "")).lower():
                time.sleep(1.2)
                continue
            return None, last
        except Exception as e:
            return None, f"ERROR {type(e).__name__}: {str(e)[:60]}"
    return None, last


def resolve_single_tt(link, fallback_title="AI TikTok Video", deadline=None):
    deadline = deadline or (time.time() + 10)
    data, _ = tikwm_call("GET", "/api/", deadline, params={"url": link, "hd": 1}, headers={"User-Agent": UA_WEB})
    if data:
        return format_tikwm_video(data, fallback_title)
    return None


def resolve_many(links, title, deadline, max_n=8):
    out = []
    for l in links[:max_n]:
        if time.time() > deadline - 2:
            break
        item = resolve_single_tt(l, title, deadline)
        if item:
            out.append(item)
        time.sleep(1.05)
    return out


@app.route('/api/tt_feed', methods=['POST'])
def tt_feed():
    raw_q = (request.json or {}).get('query', '').strip()
    t0 = time.time()
    deadline = t0 + 22          # মোট সর্বোচ্চ ২২ সেকেন্ড (Render-এর টাইমআউটের আগেই শেষ)
    debug = []

    # সরাসরি TikTok লিঙ্ক দিলে শুধু সেটাই খুলবে
    if raw_q.startswith("http") and "tiktok.com" in raw_q:
        item = resolve_single_tt(raw_q.split()[0], "TikTok Video", deadline)
        return jsonify({"ok": bool(item), "videos": [item] if item else [], "debug": []})

    if not raw_q:
        search_q = "ai generated video"
    elif "ai" not in raw_q.lower():
        search_q = f"{raw_q} ai"
    else:
        search_q = raw_q

    add_log("TikTok AI Search", search_q)
    out = []
    hdr = {"User-Agent": UA_WEB, "Referer": "https://www.tikwm.com/", "Origin": "https://www.tikwm.com"}

    # ইঞ্জিন ১: TikWM সার্চ (POST, না হলে GET)
    for attempt, method in enumerate(["POST", "GET", "POST"]):
        if out or time.time() > deadline - 3:
            break
        if method == "POST":
            data, dbg = tikwm_call("POST", "/api/feed/search", deadline,
                                   data={"keywords": search_q, "count": 20, "cursor": 0, "HD": 1}, headers=hdr)
        else:
            data, dbg = tikwm_call("GET", "/api/feed/search", deadline,
                                   params={"keywords": search_q, "count": 20, "cursor": 0}, headers=hdr)
        debug.append(f"tikwm-{method}#{attempt+1}: {dbg}")
        for v in ((data or {}).get("videos") or []):
            item = format_tikwm_video(v, search_q)
            if item:
                out.append(item)
        if not out:
            time.sleep(1.2)

    # ইঞ্জিন ২ (ব্যাকআপ): Reddit / Bing / DuckDuckGo থেকে TikTok লিঙ্ক খুঁজে TikWM দিয়ে খোলা
    if not out and time.time() < deadline - 6:
        links = []
        pat_raw = r'https?://(?:www\.|vm\.|m\.)?tiktok\.com/@[a-zA-Z0-9_.-]+/video/\d+'
        pat_enc = r'https%3A%2F%2Fwww\.tiktok\.com%2F%40[a-zA-Z0-9_.-]+%2Fvideo%2F\d+'
        sources = [
            ("reddit", "GET", f"https://www.reddit.com/search.json?q=site%3Atiktok.com+{requests.utils.quote(search_q)}&limit=25", None),
            ("bing", "GET", f"https://www.bing.com/search?q=site:tiktok.com/@+{requests.utils.quote(search_q + ' tiktok')}&count=25", None),
            ("ddg", "POST", "https://html.duckduckgo.com/html/", {"q": f"site:tiktok.com/@ {search_q}"}),
        ]
        for name, m, u, d in sources:
            if links or time.time() > deadline - 6:
                break
            try:
                resp = requests.request(m, u, data=d, headers={"User-Agent": UA_WEB}, timeout=5)
                txt = resp.text.replace("\\/", "/")
                found = re.findall(pat_raw, txt) + [requests.utils.unquote(x) for x in re.findall(pat_enc, txt)]
                found = [x.split("?")[0] for x in found]
                links = list(dict.fromkeys(found))
                debug.append(f"{name}: http={resp.status_code} links={len(links)}")
            except Exception as e:
                debug.append(f"{name}: ERROR {type(e).__name__}")
        if links:
            out = resolve_many(links, search_q, deadline)
            debug.append(f"resolved={len(out)}")

    print("[tt_feed]", search_q, "| results:", len(out), "| %.1fs |" % (time.time() - t0), " || ".join(debug), flush=True)
    return jsonify({"ok": len(out) > 0, "videos": out, "debug": debug})


@app.route('/api/tt_user', methods=['POST'])
def tt_user():
    unique_id = (request.json or {}).get('unique_id', '').strip().lstrip('@')
    if not unique_id:
        return jsonify({"ok": False, "error": "Invalid user"})
    add_log("Viewed TikTok Profile", f"@{unique_id}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/126.0.0.0 Mobile Safari/537.36",
        "Referer": "https://www.tikwm.com/"
    }
    data, dbg = tikwm_call("GET", "/api/user/posts", time.time() + 15,
                           params={"unique_id": unique_id, "count": 20, "cursor": 0}, headers=headers)
    videos = []
    for v in ((data or {}).get("videos") or []):
        item = format_tikwm_video(v, unique_id)
        if item:
            videos.append(item)
    print("[tt_user]", unique_id, "| videos:", len(videos), "|", dbg, flush=True)
    prof = {"nickname": unique_id, "unique_id": unique_id,
            "avatar": videos[0]["avatar"] if videos else "", "signature": "TikTok AI Creator"}
    return jsonify({"ok": len(videos) > 0, "profile": prof, "videos": videos})


# ---------- অ্যাডমিন ----------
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
    for k in ["app_title", "badge_text", "subtitle", "notice", "bg_image", "theme_color", "bg_color", "tt_pass", "admin_pass"]:
        if k in new_cfg:
            val = str(new_cfg.get(k, "")).strip()
            if val != "" or k in ["notice", "bg_image"]:
                SITE_CONFIG[k] = val
    if "tt_enabled" in new_cfg:
        SITE_CONFIG["tt_enabled"] = bool(new_cfg["tt_enabled"])
    if "maintenance" in new_cfg:
        SITE_CONFIG["maintenance"] = bool(new_cfg["maintenance"])
    add_log("Admin Update", "Updated site design & settings")
    return jsonify({"ok": True, "config": SITE_CONFIG})


@app.route('/api/admin/clear_logs', methods=['POST'])
def clear_logs():
    if (request.json or {}).get('password') != SITE_CONFIG["admin_pass"]:
        return jsonify({"ok": False}), 403
    ACTIVITY_LOGS.clear()
    return jsonify({"ok": True})


@app.route('/api/log_event', methods=['POST'])
def log_event():
    d = request.json or {}
    add_log(str(d.get("action", "Activity"))[:40], d.get("detail", ""))
    return jsonify({"ok": True})


# ---------- প্রক্সি ----------
@app.route('/proxy_stream')
def proxy_stream():
    video_url = request.args.get('url', '')
    if not is_safe_url(video_url):
        return "", 400
    headers = {'User-Agent': UA_WEB, 'Referer': 'https://www.tikwm.com/'}
    range_header = request.headers.get('Range')
    if range_header:
        headers['Range'] = range_header
    try:
        req = requests.get(video_url, headers=headers, stream=True, timeout=20)
    except Exception:
        return "", 502
    resp_headers = {
        'Content-Type': req.headers.get('Content-Type', 'video/mp4'),
        'Accept-Ranges': 'bytes',
        'Cache-Control': 'no-cache'
    }
    if 'Content-Length' in req.headers:
        resp_headers['Content-Length'] = req.headers['Content-Length']
    if 'Content-Range' in req.headers:
        resp_headers['Content-Range'] = req.headers['Content-Range']
    return Response(req.iter_content(chunk_size=262144), status=req.status_code, headers=resp_headers)


@app.route('/proxy_img')
def proxy_img():
    img_url = request.args.get('url', '')
    if not is_safe_url(img_url):
        return "", 400
    headers = {'User-Agent': UA_WEB, 'Referer': 'https://www.tikwm.com/'}
    try:
        r = requests.get(img_url, headers=headers, timeout=10)
        ctype = r.headers.get('Content-Type', 'image/jpeg')
        if r.status_code == 200 and r.content and ctype.startswith('image'):
            return Response(r.content, content_type=ctype, headers={'Cache-Control': 'public, max-age=3600'})
    except Exception:
        pass
    return "", 404


# ---------- সাধারণ ডাউনলোডার (YouTube / FB / Insta / TikTok লিঙ্ক) ----------
def fetch_via_cobalt(url, deadline):
    instances = ["https://api.cobalt.tools/", "https://cobalt-api.kwiatekmiki.com/", "https://cobalt.api.timelessnesses.me/"]
    headers = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": UA_WEB}
    for api_url in instances:
        if time.time() > deadline - 3:
            break
        formats, title = [], "Debjit_HD_Media"
        try:
            # প্রথমে একটা টেস্ট রিকোয়েস্ট; ব্যর্থ হলে সঙ্গে সঙ্গে পরের সার্ভারে
            res = requests.post(api_url, json={"url": url, "videoQuality": "720", "filenameStyle": "basic"}, headers=headers, timeout=5)
            if res.status_code != 200:
                continue
            qualities = ["1080", "720", "480", "360"] if "youtu" in url else ["720"]
            for q in qualities:
                if time.time() > deadline - 2:
                    break
                res = requests.post(api_url, json={"url": url, "videoQuality": q, "filenameStyle": "basic"}, headers=headers, timeout=5)
                if res.status_code == 200:
                    data = res.json()
                    if data.get("url") and data.get("status") in ["tunnel", "redirect", "stream"]:
                        if data.get("filename"):
                            title = data["filename"].rsplit('.', 1)[0]
                        lbl = f"{q}p HD" if int(q) >= 720 else f"{q}p MP4"
                        if not any(f['label'] == lbl for f in formats):
                            formats.append({'type': 'mp4', 'label': lbl, 'size': 'HD Video', 'url': data["url"], 'orig': url, 'q': q})
            aud = requests.post(api_url, json={"url": url, "downloadMode": "audio", "audioFormat": "mp3"}, headers=headers, timeout=5)
            if aud.status_code == 200 and aud.json().get("url"):
                formats.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': 'High Quality', 'url': aud.json()["url"], 'orig': url, 'q': 'audio'})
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
        return jsonify({'error': '⚠️ সঠিক লিঙ্ক দিন!'}), 400
    url = match.group(0)
    add_log("All Downloader Link", url)
    deadline = time.time() + 40

    if "tiktok.com" in url:
        d, dbg = tikwm_call("GET", "/api/", time.time() + 12, params={"url": url, "hd": 1}, headers={"User-Agent": UA_WEB})
        print("[get_formats tiktok]", dbg, flush=True)
        if d:
            fm = []
            if d.get("hdplay"):
                fm.append({'type': 'mp4', 'label': '1080p Full HD (No Watermark)', 'size': 'Ultra HD', 'url': fix_url(d["hdplay"]), 'orig': url, 'q': '1080'})
            if d.get("play"):
                fm.append({'type': 'mp4', 'label': '720p HD (No Watermark)', 'size': 'HD MP4', 'url': fix_url(d["play"]), 'orig': url, 'q': '720'})
            if d.get("music"):
                fm.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': 'Original Audio', 'url': fix_url(d["music"]), 'orig': url, 'q': 'audio'})
            if fm:
                return jsonify({'title': d.get('title') or 'TikTok_HD_Video',
                                'thumbnail': '/proxy_img?url=' + requests.utils.quote(fix_url(d.get('cover', ''))),
                                'formats': fm})

    cobalt_data = fetch_via_cobalt(url, deadline - 20)
    if cobalt_data:
        return jsonify(cobalt_data)

    ydl_opts = {'quiet': True, 'no_warnings': True, 'socket_timeout': 15,
                'extractor_args': {'youtube': {'player_client': ['android', 'ios', 'tv_embedded', 'web']}}}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return jsonify({
                'title': info.get('title', 'Debjit_Media'),
                'thumbnail': info.get('thumbnail', ''),
                'formats': [
                    {'type': 'mp4', 'label': '1080p Full HD MP4', 'size': 'Playable MP4', 'url': url, 'orig': url, 'q': '1080'},
                    {'type': 'mp4', 'label': '720p HD MP4', 'size': 'Playable MP4', 'url': url, 'orig': url, 'q': '720'},
                    {'type': 'mp4', 'label': '480p Standard MP4', 'size': 'Playable MP4', 'url': url, 'orig': url, 'q': '480'},
                    {'type': 'mp3', 'label': 'MP3 / M4A Audio', 'size': 'High Quality', 'url': url, 'orig': url, 'q': 'audio'}
                ]
            })
    except Exception as e:
        print("[get_formats yt-dlp fail]", type(e).__name__, str(e)[:200], flush=True)
        return jsonify({'error': '⚠️ এই লিঙ্ক থেকে ভিডিও আনা যাচ্ছে না (সার্ভার ব্লকড বা লিঙ্ক প্রাইভেট হতে পারে)। অন্য লিঙ্ক চেষ্টা করুন।'}), 502


@app.route('/download')
def download():
    media_url = request.args.get('url', '')
    orig_url = request.args.get('orig', '') or media_url
    req_type = request.args.get('type', 'mp4')
    quality = request.args.get('q', '720')
    raw_title = request.args.get('title', 'debjit_media')
    add_log(f"Downloaded ({req_type.upper()})", raw_title)

    if not is_safe_url(orig_url) or (media_url and not is_safe_url(media_url)):
        return "⚠️ অবৈধ লিঙ্ক।", 400

    safe_title = "".join([c for c in raw_title if c.isalnum() or c in (' ', '-', '_')]).strip()[:50] or "debjit_media"
    headers = {'User-Agent': UA_WEB, 'Referer': 'https://www.tikwm.com/'}

    is_page_url = any(d in media_url for d in ["youtube.com/watch", "youtu.be/", "facebook.com/", "fb.watch/", "instagram.com/", "tiktok.com/@"])
    if media_url and not is_page_url:
        try:
            r = requests.get(media_url, headers=headers, stream=True, timeout=15)
            ctype = r.headers.get('Content-Type', '').lower()
            clen = int(r.headers.get('Content-Length', 0) or 0)
            if r.status_code in [200, 206] and ('video' in ctype or 'audio' in ctype or 'octet-stream' in ctype) and (clen == 0 or clen > 10000):
                if req_type == "mp3":
                    ext = "mp3" if "mpeg" in ctype else "m4a"
                    mime = "audio/mpeg" if ext == "mp3" else "audio/mp4"
                else:
                    ext, mime = "mp4", "video/mp4"
                resp_headers = {'Content-Disposition': f'attachment; filename="{safe_title}.{ext}"'}
                if clen > 0:
                    resp_headers['Content-Length'] = str(clen)
                return Response(r.iter_content(chunk_size=262144), content_type=mime, headers=resp_headers)
            r.close()
        except Exception:
            pass

    tmp_dir = tempfile.mkdtemp()
    try:
        out_tmpl = os.path.join(tmp_dir, "media.%(ext)s")
        if req_type == "mp3" or quality == "audio":
            fmt_str = "bestaudio[ext=m4a]/bestaudio/best"
        else:
            h = quality if quality.isdigit() else "720"
            fmt_str = f"best[ext=mp4][vcodec!=none][acodec!=none][height<={h}]/best[ext=mp4][vcodec!=none][acodec!=none]/best[vcodec!=none][acodec!=none]/best"

        ydl_opts = {
            'format': fmt_str,
            'outtmpl': out_tmpl,
            'quiet': True,
            'no_warnings': True,
            'socket_timeout': 20,
            'extractor_args': {'youtube': {'player_client': ['android', 'ios', 'tv_embedded', 'web']}}
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([orig_url])

        files = os.listdir(tmp_dir)
        if files:
            fpath = os.path.join(tmp_dir, files[0])
            real_ext = files[0].rsplit('.', 1)[-1].lower()
            if real_ext not in ['mp4', 'm4a', 'mp3', 'webm']:
                real_ext = 'm4a' if req_type == 'mp3' else 'mp4'
            return send_file(fpath, as_attachment=True, download_name=f"{safe_title}.{real_ext}")
    except Exception as e:
        print("[download fail]", type(e).__name__, str(e)[:200], flush=True)

    return "⚠️ এই ভিডিওটি সাময়িকভাবে ডাউনলোড করা যাচ্ছে না। অন্য ভিডিও বা অন্য কোয়ালিটি চেষ্টা করুন।", 400


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
