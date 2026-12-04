from flask import Flask, render_template, request, jsonify, Response, send_file
from datetime import datetime
import yt_dlp
import requests
import tempfile
import shutil
import re
import os

app = Flask(__name__)

SITE_CONFIG = {
    "app_title": "⚡ Deb Web Downloader",
    "badge_text": "👑 WITH AI TIKTOK PRIME",
    "subtitle": "TikTok, YouTube, Instagram ও Facebook ভিডিও ডাউনলোডার",
    "notice": "",
    "bg_image": "",
    "theme_color": "#0284c7",
    "bg_color": "#020617",
    "tt_pass": "DEBJIT@",
    "admin_pass": "8617809014",
    "tt_enabled": True,
    "maintenance": False
}

ACTIVITY_LOGS = []

def add_log(action, detail=""):
    ip = request.headers.get('X-Forwarded-For', request.remote_addr or 'Unknown').split(',')[0].strip()
    ua = request.headers.get('User-Agent', '')
    device = "Mobile" if any(x in ua for x in ["Mobile", "Android", "iPhone"]) else "PC"
    ACTIVITY_LOGS.insert(0, {
        "time": datetime.now().strftime("%d %b, %I:%M %p"),
        "ip": ip,
        "device": device,
        "action": action,
        "detail": detail[:90]
    })
    if len(ACTIVITY_LOGS) > 100:
        ACTIVITY_LOGS.pop()

def fix_url(u):
    if not u:
        return ""
    return f"https://www.tikwm.com{u}" if u.startswith("/") else u

def format_tikwm_video(v, fallback_title="AI Video"):
    sd = fix_url(v.get("play"))
    if not sd:
        return None
    author_obj = v.get("author") or {}
    return {
        "id": str(v.get("video_id") or v.get("id") or ""),
        "title": v.get("title") or fallback_title,
        "author": author_obj.get("nickname") or "AI Creator",
        "unique_id": author_obj.get("unique_id") or "",
        "avatar": fix_url(author_obj.get("avatar")),
        "cover": fix_url(v.get("cover") or v.get("origin_cover")),
        "play": sd,
        "hdplay": fix_url(v.get("hdplay") or sd),
        "music": fix_url(v.get("music")),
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

@app.route('/api/verify_tt', methods=['POST'])
def verify_tt():
    pw = (request.json or {}).get('password', '').strip()
    if not SITE_CONFIG["tt_enabled"]:
        return jsonify({"ok": False, "error": "TikTok Prime সাময়িকভাবে বন্ধ আছে!"})
    if pw == SITE_CONFIG["tt_pass"]:
        add_log("AI TikTok Unlocked", "Accessed AI TikTok Prime")
        return jsonify({"ok": True})
    add_log("Failed TikTok Login", f"Tried: {pw}")
    return jsonify({"ok": False, "error": "❌ ভুল পাসওয়ার্ড!"})

@app.route('/api/tt_feed', methods=['POST'])
def tt_feed():
    raw_q = (request.json or {}).get('query', '').strip()
    if not raw_q:
        search_q = "ai generated video viral"
    elif "ai" not in raw_q.lower():
        search_q = f"{raw_q} ai generated"
    else:
        search_q = raw_q

    add_log("AI Video Search", search_q)
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/126.0.0.0 Mobile Safari/537.36",
        "Accept": "application/json",
        "Referer": "https://www.tikwm.com/"
    }
    out = []

    # ইঞ্জিন ১: TikWM Search
    try:
        r = requests.post("https://www.tikwm.com/api/feed/search", data={"keywords": search_q, "count": 16, "cursor": 0}, headers=headers, timeout=6).json()
        for v in ((r.get("data") or {}).get("videos") or []):
            item = format_tikwm_video(v, search_q)
            if item:
                out.append(item)
    except Exception:
        pass

    # ইঞ্জিন ২: TikWM AI Challenge Posts
    if not out:
        for tag in ["aivideo", "talkingfruit", "aigenerated", "aicat"]:
            try:
                cr = requests.get("https://www.tikwm.com/api/challenge/posts", params={"challenge_name": tag, "count": 14, "cursor": 0}, headers=headers, timeout=5).json()
                for v in ((cr.get("data") or {}).get("videos") or []):
                    item = format_tikwm_video(v, f"#{tag}")
                    if item:
                        out.append(item)
                if out:
                    break
            except Exception:
                continue

    # ইঞ্জিন ৩: YouTube AI Shorts Search
    if not out:
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                'extractor_args': {'youtube': {'player_client': ['android', 'web']}}
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch16:{search_q} shorts", download=False)
                for e in (info.get('entries') or []):
                    if e and e.get('id'):
                        vid_id = e['id']
                        ch_id = e.get('channel_id') or e.get('uploader_id') or ""
                        ch_name = e.get('uploader') or e.get('channel') or "AI Creator"
                        thumb = f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"
                        yt_url = f"https://www.youtube.com/watch?v={vid_id}"
                        out.append({
                            "id": vid_id,
                            "title": e.get('title') or search_q,
                            "author": ch_name,
                            "unique_id": ch_id,
                            "avatar": "https://cdn-icons-png.flaticon.com/512/4712/4712109.png",
                            "cover": thumb,
                            "play": yt_url,
                            "hdplay": yt_url,
                            "music": yt_url,
                            "source": "youtube"
                        })
        except Exception:
            pass

    return jsonify({"ok": len(out) > 0, "videos": out})

# ১০০% প্লে-যোগ্য কোয়ালিটি অপশন বের করা (Unsupported এরর বন্ধ করার জন্য)
@app.route('/api/get_video_qualities', methods=['POST'])
def get_video_qualities():
    data = request.json or {}
    source = data.get('source', 'tiktok')

    if source == 'tiktok':
        formats = []
        if data.get('hdplay'):
            formats.append({'type': 'mp4', 'label': '1080p Full HD (No Watermark)', 'url': data['hdplay'], 'orig': data['hdplay']})
        if data.get('play'):
            formats.append({'type': 'mp4', 'label': '720p HD (No Watermark)', 'url': data['play'], 'orig': data['play']})
        if data.get('music'):
            formats.append({'type': 'mp3', 'label': 'MP3 Original Audio', 'url': data['music'], 'orig': data['music']})
        return jsonify({"ok": True, "formats": formats})

    url = data.get('url', '')
    formats = []
    # সরাসরি সার্ভার-সাইড yt-dlp ডাউনলোড টোকেন পাঠানো যাতে আসল প্লে-যোগ্য MP4/M4A ফাইল নামবে
    for q, lbl in [("1080", "1080p Full HD MP4"), ("720", "720p HD MP4"), ("480", "480p Standard MP4"), ("360", "360p Data Saver MP4")]:
        formats.append({'type': 'mp4', 'label': lbl, 'url': url, 'orig': url, 'q': q})
    formats.append({'type': 'mp3', 'label': 'MP3 / M4A High Quality Audio', 'url': url, 'orig': url, 'q': 'audio'})
    return jsonify({"ok": True, "formats": formats})

@app.route('/api/tt_user', methods=['POST'])
def tt_user():
    data = request.json or {}
    unique_id = data.get('unique_id', '').strip().lstrip('@')
    source = data.get('source', 'tiktok')
    nickname = data.get('nickname', unique_id)
    add_log("Viewed Creator Profile", f"{nickname} ({unique_id})")

    if source == 'youtube' or unique_id.startswith('UC'):
        try:
            ydl_opts = {'quiet': True, 'no_warnings': True, 'extract_flat': True}
            ch_url = f"https://www.youtube.com/channel/{unique_id}/shorts" if unique_id.startswith('UC') else f"https://www.youtube.com/{unique_id}/shorts"
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(ch_url, download=False)
                videos = []
                for e in (info.get('entries') or [])[:16]:
                    if e and e.get('id'):
                        vid_id = e['id']
                        yt_url = f"https://www.youtube.com/watch?v={vid_id}"
                        videos.append({
                            "id": vid_id,
                            "title": e.get('title') or "AI Short",
                            "author": nickname,
                            "unique_id": unique_id,
                            "avatar": "https://cdn-icons-png.flaticon.com/512/4712/4712109.png",
                            "cover": f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg",
                            "play": yt_url,
                            "hdplay": yt_url,
                            "music": yt_url,
                            "source": "youtube"
                        })
                return jsonify({
                    "ok": len(videos) > 0,
                    "profile": {"nickname": nickname, "unique_id": unique_id, "avatar": "https://cdn-icons-png.flaticon.com/512/4712/4712109.png", "signature": "AI Video Creator Channel"},
                    "videos": videos
                })
        except Exception:
            return jsonify({"ok": False})

    headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 Chrome/126.0.0.0 Mobile Safari/537.36", "Referer": "https://www.tikwm.com/"}
    try:
        ur = requests.get("https://www.tikwm.com/api/user/posts", params={"unique_id": unique_id, "count": 20, "cursor": 0}, headers=headers, timeout=8).json()
        vids_raw = (ur.get("data") or {}).get("videos") or []
        videos = [format_tikwm_video(v, unique_id) for v in vids_raw if format_tikwm_video(v, unique_id)]
        return jsonify({
            "ok": len(videos) > 0,
            "profile": {"nickname": nickname, "unique_id": unique_id, "avatar": videos[0]["avatar"] if videos else "", "signature": "AI Video Creator"},
            "videos": videos
        })
    except Exception:
        return jsonify({"ok": False})

@app.route('/api/admin/data', methods=['POST'])
def admin_data():
    pw = (request.json or {}).get('password', '').strip()
    if pw != SITE_CONFIG["admin_pass"]:
        return jsonify({"ok": False, "error": "❌ ভুল অ্যাডমিন পাসওয়ার্ড!"}), 403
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
    add_log(d.get("action", "Activity"), d.get("detail", ""))
    return jsonify({"ok": True})

@app.route('/proxy_stream')
def proxy_stream():
    video_url = request.args.get('url')
    if not video_url:
        return "", 400
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36',
        'Referer': 'https://www.tiktok.com/'
    }
    range_header = request.headers.get('Range')
    if range_header:
        headers['Range'] = range_header
    req = requests.get(video_url, headers=headers, stream=True)
    resp_headers = {'Content-Type': req.headers.get('Content-Type', 'video/mp4'), 'Accept-Ranges': 'bytes'}
    if 'Content-Length' in req.headers:
        resp_headers['Content-Length'] = req.headers['Content-Length']
    if 'Content-Range' in req.headers:
        resp_headers['Content-Range'] = req.headers['Content-Range']
    return Response(req.iter_content(chunk_size=524288), status=req.status_code, headers=resp_headers)

def fetch_via_cobalt(url):
    cobalt_instances = ["https://api.cobalt.tools/", "https://cobalt-api.kwiatekmiki.com/", "https://cobalt.api.timelessnesses.me/"]
    headers = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0 Chrome/126.0.0.0 Safari/537.36"}
    formats, title = [], "Debjit_HD_Media"
    for api_url in cobalt_instances:
        try:
            for q in ["1080", "720", "480", "360"]:
                res = requests.post(api_url, json={"url": url, "videoQuality": q, "filenameStyle": "basic"}, headers=headers, timeout=8)
                if res.status_code == 200:
                    data = res.json()
                    if data.get("url") and data.get("status") in ["tunnel", "redirect", "stream"]:
                        if data.get("filename"):
                            title = data["filename"].rsplit('.', 1)[0]
                        lbl = f"{q}p HD" if int(q) >= 720 else f"{q}p MP4"
                        if not any(f['label'] == lbl for f in formats):
                            formats.append({'type': 'mp4', 'label': lbl, 'size': 'HD Video', 'url': data["url"], 'orig': url, 'q': q})
                        if "youtu" not in url:
                            break
            aud_res = requests.post(api_url, json={"url": url, "downloadMode": "audio", "audioFormat": "mp3"}, headers=headers, timeout=8)
            if aud_res.status_code == 200 and aud_res.json().get("url"):
                formats.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': 'High Quality', 'url': aud_res.json()["url"], 'orig': url, 'q': 'audio'})
            if formats:
                return {'title': title, 'thumbnail': '', 'formats': formats}
        except Exception:
            continue
    return None

@app.route('/get_formats', methods=['POST'])
def get_formats():
    if SITE_CONFIG["maintenance"]:
        return jsonify({'error': '⚠️ ওয়েবসাইটটি এখন রক্ষণাবেক্ষণের জন্য সাময়িকভাবে বন্ধ আছে।'}), 503
    raw_text = (request.json or {}).get('url', '').strip()
    match = re.search(r'https?://[^\s]+', raw_text)
    if not match:
        return jsonify({'error': '⚠️ সঠিক লিঙ্ক দিন!'}), 400
    url = match.group(0)
    add_log("Link Checked", url)

    cobalt_data = fetch_via_cobalt(url)
    if cobalt_data:
        return jsonify(cobalt_data)

    ydl_opts = {'quiet': True, 'no_warnings': True, 'extractor_args': {'youtube': {'player_client': ['tv_embedded', 'android_vr', 'ios', 'web']}}}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats_list, seen = [], set()
            all_formats = sorted(info.get('formats', []), key=lambda x: x.get('height') or 0, reverse=True)
            for f in all_formats:
                h, f_url = f.get('height'), f.get('url')
                if f.get('vcodec') != 'none' and f.get('acodec') != 'none' and f_url and h:
                    lbl = f"{h}p HD" if h >= 720 else f"{h}p MP4"
                    if lbl not in seen:
                        seen.add(lbl)
                        sz = f.get('filesize') or f.get('filesize_approx')
                        formats_list.append({'type': 'mp4', 'label': lbl, 'size': f"{round(sz/1048576, 1)} MB" if sz else "With Audio", 'url': f_url, 'orig': url, 'q': str(h)})
            if not formats_list and info.get('url'):
                formats_list.append({'type': 'mp4', 'label': 'Best Quality HD MP4', 'size': 'Original HD', 'url': info.get('url'), 'orig': url, 'q': '720'})
            for f in all_formats:
                if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url'):
                    sz = f.get('filesize') or f.get('filesize_approx')
                    formats_list.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': f"{round(sz/1048576, 1)} MB" if sz else "High Quality", 'url': f.get('url'), 'orig': url, 'q': 'audio'})
                    break
            return jsonify({'title': info.get('title', 'Debjit_Media'), 'thumbnail': info.get('thumbnail', ''), 'formats': formats_list})
    except Exception:
        return jsonify({'error': '⚠️ এই ভিডিওটি প্রাইভেট বা সাময়িকভাবে ব্লক করা আছে। অন্য পাবলিক লিঙ্ক দিয়ে দেখুন।'}), 500

# ১০০% প্লে-যোগ্য ফাইল ডাউনলোড ইঞ্জিন (Unsupported ফাইল এরর সম্পূর্ণ বন্ধ!)
@app.route('/download')
def download():
    media_url = request.args.get('url', '')
    orig_url = request.args.get('orig', '') or media_url
    req_type = request.args.get('type', 'mp4')
    quality = request.args.get('q', '720')
    raw_title = request.args.get('title', 'debjit_media')
    add_log(f"Downloaded ({req_type.upper()})", raw_title)

    safe_title = "".join([c for c in raw_title if c.isalnum() or c in (' ', '-', '_')]).strip()[:50] or "debjit_media"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36',
        'Referer': 'https://www.tiktok.com/' if 'tiktok' in media_url or 'tikwm' in media_url else 'https://www.youtube.com/'
    }

    # ১. যদি সরাসরি মিডিয়া লিঙ্ক হয় (YouTube পেজ লিঙ্ক নয়), তবে আগে আসল ভিডিও/অডিও কি না যাচাই করে স্ট্রিম করা
    if media_url and "youtube.com/watch" not in media_url and "youtu.be/" not in media_url:
        try:
            r = requests.get(media_url, headers=headers, stream=True, timeout=15)
            ctype = r.headers.get('Content-Type', '').lower()
            clen = int(r.headers.get('Content-Length', 0))
            # HTML বা খালি ফাইল হলে স্কিপ করে yt-dlp ব্যাকআপে যাবে (যাতে Unsupported ফাইল না নামে!)
            if r.status_code in [200, 206] and 'text/html' not in ctype and (clen == 0 or clen > 8000):
                ext = "m4a" if ("mp4" in ctype or "m4a" in ctype) and req_type == "mp3" else ("mp3" if req_type == "mp3" else "mp4")
                mime = "audio/mp4" if ext == "m4a" else ("audio/mpeg" if ext == "mp3" else "video/mp4")
                resp_headers = {'Content-Disposition': f'attachment; filename="{safe_title}.{ext}"'}
                if clen > 0:
                    resp_headers['Content-Length'] = str(clen)
                return Response(r.iter_content(chunk_size=524288), content_type=mime, headers=resp_headers)
        except Exception:
            pass

    # ২. yt-dlp দিয়ে সরাসরি আসল প্লে-যোগ্য ফাইল ডাউনলোড করে পাঠানো (YouTube / FB / Insta / TikTok সব সাইটে কাজ করবে)
    tmp_dir = tempfile.mkdtemp()
    try:
        out_tmpl = os.path.join(tmp_dir, "media.%(ext)s")
        if req_type == "mp3" or quality == "audio":
            fmt_str = "bestaudio[ext=m4a]/bestaudio/best"
        else:
            h = quality if quality.isdigit() else "720"
            fmt_str = f"best[ext=mp4][height<={h}]/best[height<={h}]/best[ext=mp4]/best"

        ydl_opts = {
            'format': fmt_str,
            'outtmpl': out_tmpl,
            'quiet': True,
            'no_warnings': True,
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
    except Exception:
        pass

    return "⚠️ এই ভিডিওটি সাময়িকভাবে ডাউনলোড করা যাচ্ছে না। অন্য কোয়ালিটি বা অন্য ভিডিও চেষ্টা করুন।", 400

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
