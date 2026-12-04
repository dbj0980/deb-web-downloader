from flask import Flask, render_template, request, jsonify, Response, send_file
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import yt_dlp
import requests
import tempfile
import random
import string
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

# TikTok অফিশিয়াল মোবাইল API রেসপন্স পার্স করা
def parse_aweme_item(aweme, fallback_title="AI TikTok Video"):
    try:
        vid_id = str(aweme.get("aweme_id") or "")
        video_obj = aweme.get("video") or {}
        play_urls = (video_obj.get("play_addr") or {}).get("url_list") or []
        cover_urls = (video_obj.get("cover") or {}).get("url_list") or (video_obj.get("origin_cover") or {}).get("url_list") or []
        if not play_urls:
            return None
        play_url = play_urls[-1]
        cover_url = cover_urls[0] if cover_urls else ""
        author_obj = aweme.get("author") or {}
        uid = author_obj.get("unique_id") or ""
        nick = author_obj.get("nickname") or "AI Creator"
        av_urls = (author_obj.get("avatar_thumb") or {}).get("url_list") or []
        music_urls = ((aweme.get("music") or {}).get("play_url") or {}).get("url_list") or []
        orig_tt = f"https://www.tiktok.com/@{uid}/video/{vid_id}" if (uid and vid_id) else play_url
        return {
            "id": vid_id,
            "title": aweme.get("desc") or fallback_title,
            "author": nick,
            "unique_id": uid,
            "avatar": av_urls[0] if av_urls else "",
            "cover": cover_url,
            "play": play_url,
            "hdplay": play_url,
            "music": music_urls[0] if music_urls else play_url,
            "orig": orig_tt,
            "source": "tiktok"
        }
    except Exception:
        return None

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

def resolve_single_tt(link, fallback_title):
    try:
        vr = requests.get("https://www.tikwm.com/api/", params={"url": link, "hd": 1}, timeout=6).json()
        if vr.get("code") == 0 and vr.get("data"):
            return format_tikwm_video(vr["data"], fallback_title)
    except Exception:
        pass
    return None

# সরাসরি আমেরিকান সার্ভার থেকে TikTok অফিশিয়াল মোবাইল API + মাল্টি-ইঞ্জিন সার্চ
@app.route('/api/tt_feed', methods=['POST'])
def tt_feed():
    raw_q = (request.json or {}).get('query', '').strip()
    if not raw_q:
        search_q = "ai generated video"
    elif "ai" not in raw_q.lower():
        search_q = f"{raw_q} ai"
    else:
        search_q = raw_q

    add_log("TikTok AI Search", search_q)
    out = []

    # ইঞ্জিন ১: TikTok Official Mobile App Search API (আমেরিকান সার্ভার থেকে সরাসরি কাজ করে)
    iid = "".join(random.choices(string.digits, k=19))
    did = "".join(random.choices(string.digits, k=19))
    mobile_headers = {
        "User-Agent": "com.zhiliaoapp.musically/2023105030 (Linux; U; Android 13; en_US; Pixel 7; Build/TD1A.220804.031; Cronet/TTNetVersion:b4d74d15)",
        "Accept": "application/json"
    }
    for host in ["api16-normal-c-useast1a.tiktokv.com", "api19-normal-c-useast1a.tiktokv.com", "api22-normal-c-useast1a.tiktokv.com"]:
        if out:
            break
        try:
            url = f"https://{host}/aweme/v1/general/search/single/"
            params = {
                "keyword": search_q,
                "offset": 0,
                "count": 20,
                "is_pull_refresh": 0,
                "search_source": "normal_search",
                "iid": iid,
                "device_id": did,
                "ac": "wifi",
                "channel": "googleplay",
                "aid": "1233",
                "app_name": "musical_ly",
                "version_code": "310503",
                "version_name": "31.5.3",
                "device_platform": "android",
                "os_version": "13",
                "region": "US",
                "language": "en"
            }
            r = requests.get(url, params=params, headers=mobile_headers, timeout=8).json()
            for block in (r.get("data") or []):
                aweme = block.get("aweme_info")
                if aweme:
                    item = parse_aweme_item(aweme, search_q)
                    if item:
                        out.append(item)
        except Exception:
            continue

    # ইঞ্জিন ২: TikTok Official Feed API (যদি সার্চ ব্লক থাকে, তবে অফিশিয়াল ফীড থেকে আনা)
    if not out:
        try:
            f_url = "https://api16-normal-c-useast1a.tiktokv.com/aweme/v1/feed/"
            f_params = {"iid": iid, "device_id": did, "aid": "1233", "app_name": "musical_ly", "version_code": "310503", "device_platform": "android", "count": 20, "region": "US"}
            fr = requests.get(f_url, params=f_params, headers=mobile_headers, timeout=8).json()
            for aweme in (fr.get("aweme_list") or []):
                item = parse_aweme_item(aweme, search_q)
                if item:
                    out.append(item)
        except Exception:
            pass

    # ইঞ্জিন ৩: TikWM API
    if not out:
        web_headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36", "Referer": "https://www.tikwm.com/"}
        try:
            r = requests.post("https://www.tikwm.com/api/feed/search", data={"keywords": search_q, "count": 20, "cursor": 0}, headers=web_headers, timeout=7).json()
            for v in ((r.get("data") or {}).get("videos") or []):
                item = format_tikwm_video(v, search_q)
                if item:
                    out.append(item)
        except Exception:
            pass

    # ইঞ্জিন ৪: ওয়েব স্ক্র্যাপার + TikWM রিজলভার
    if not out:
        web_headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"}
        try:
            html = requests.post("https://html.duckduckgo.com/html/", data={"q": f"site:tiktok.com/@ {search_q}"}, headers=web_headers, timeout=7).text
            links = list(dict.fromkeys(re.findall(r'https://www\.tiktok\.com/@[^/"&?]+/video/\d+', html)))[:12]
            if links:
                with ThreadPoolExecutor(max_workers=6) as ex:
                    res = list(ex.map(lambda l: resolve_single_tt(l, search_q), links))
                out = [x for x in res if x]
        except Exception:
            pass

    return jsonify({"ok": len(out) > 0, "videos": out})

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
    try:
        ur = requests.get("https://www.tikwm.com/api/user/posts", params={"unique_id": unique_id, "count": 20, "cursor": 0}, headers=headers, timeout=10).json()
        vids_raw = (ur.get("data") or {}).get("videos") or []
        videos = [format_tikwm_video(v, unique_id) for v in vids_raw if format_tikwm_video(v, unique_id)]
        prof = {"nickname": unique_id, "unique_id": unique_id, "avatar": videos[0]["avatar"] if videos else "", "signature": "TikTok AI Creator"}
        return jsonify({"ok": len(videos) > 0, "profile": prof, "videos": videos})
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

# ইমেজ প্রক্সি (যাতে ভারতে TikTok থাম্বনেইল ছবিগুলো কোনো ব্লক ছাড়াই লোড হয়!)
@app.route('/proxy_img')
def proxy_img():
    img_url = request.args.get('url')
    if not img_url:
        return "", 400
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36', 'Referer': 'https://www.tiktok.com/'}
    try:
        r = requests.get(img_url, headers=headers, timeout=8)
        return Response(r.content, content_type=r.headers.get('Content-Type', 'image/jpeg'))
    except Exception:
        return "", 404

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
    add_log("All Downloader Link", url)

    if "tiktok.com" in url:
        try:
            r = requests.get("https://www.tikwm.com/api/", params={"url": url, "hd": 1}, timeout=10).json()
            if r.get("code") == 0 and r.get("data"):
                d = r["data"]
                fm = []
                if d.get("hdplay"):
                    fm.append({'type': 'mp4', 'label': '1080p Full HD (No Watermark)', 'size': 'Ultra HD', 'url': fix_url(d["hdplay"]), 'orig': url, 'q': '1080'})
                if d.get("play"):
                    fm.append({'type': 'mp4', 'label': '720p HD (No Watermark)', 'size': 'HD MP4', 'url': fix_url(d["play"]), 'orig': url, 'q': '720'})
                if d.get("music"):
                    fm.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': 'Original Audio', 'url': fix_url(d["music"]), 'orig': url, 'q': 'audio'})
                if fm:
                    return jsonify({'title': d.get('title') or 'TikTok_HD_Video', 'thumbnail': '/proxy_img?url=' + requests.utils.quote(fix_url(d.get('cover', ''))), 'formats': fm})
        except Exception:
            pass

    cobalt_data = fetch_via_cobalt(url)
    if cobalt_data:
        return jsonify(cobalt_data)

    ydl_opts = {'quiet': True, 'no_warnings': True, 'extractor_args': {'youtube': {'player_client': ['android', 'ios', 'tv_embedded', 'web']}}}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = info.get('title', 'Debjit_Media')
            thumb = info.get('thumbnail', '')
            formats_list = [
                {'type': 'mp4', 'label': '1080p Full HD MP4', 'size': 'Playable MP4', 'url': url, 'orig': url, 'q': '1080'},
                {'type': 'mp4', 'label': '720p HD MP4', 'size': 'Playable MP4', 'url': url, 'orig': url, 'q': '720'},
                {'type': 'mp4', 'label': '480p Standard MP4', 'size': 'Playable MP4', 'url': url, 'orig': url, 'q': '480'},
                {'type': 'mp3', 'label': 'MP3 / M4A Audio', 'size': 'High Quality', 'url': url, 'orig': url, 'q': 'audio'}
            ]
            return jsonify({'title': title, 'thumbnail': thumb, 'formats': formats_list})
    except Exception:
        return jsonify({
            'title': 'Social_Media_Video',
            'thumbnail': '',
            'formats': [
                {'type': 'mp4', 'label': 'Best Quality HD MP4', 'size': 'Auto HD', 'url': url, 'orig': url, 'q': '720'},
                {'type': 'mp3', 'label': 'Audio Track', 'size': 'High Quality', 'url': url, 'orig': url, 'q': 'audio'}
            ]
        })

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
        'Referer': 'https://www.tiktok.com/'
    }

    is_page_url = any(d in media_url for d in ["youtube.com/watch", "youtu.be/", "facebook.com/", "fb.watch/", "instagram.com/", "tiktok.com/@"])
    if media_url and not is_page_url:
        try:
            r = requests.get(media_url, headers=headers, stream=True, timeout=15)
            ctype = r.headers.get('Content-Type', '').lower()
            clen = int(r.headers.get('Content-Length', 0))
            if r.status_code in [200, 206] and ('video' in ctype or 'audio' in ctype or 'octet-stream' in ctype) and (clen == 0 or clen > 10000):
                if req_type == "mp3":
                    ext = "mp3" if "mpeg" in ctype else "m4a"
                    mime = "audio/mpeg" if ext == "mp3" else "audio/mp4"
                else:
                    ext = "mp4"
                    mime = "video/mp4"
                resp_headers = {'Content-Disposition': f'attachment; filename="{safe_title}.{ext}"'}
                if clen > 0:
                    resp_headers['Content-Length'] = str(clen)
                return Response(r.iter_content(chunk_size=524288), content_type=mime, headers=resp_headers)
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

    return "⚠️ এই ভিডিওটি সাময়িকভাবে ডাউনলোড করা যাচ্ছে না। অন্য ভিডিও বা অন্য কোয়ালিটি চেষ্টা করুন।", 400

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
