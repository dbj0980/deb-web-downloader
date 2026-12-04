from flask import Flask, render_template, request, jsonify, Response
import yt_dlp
import requests
import re
import os

app = Flask(__name__)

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
    return render_template('index.html')

@app.route('/manifest.json')
def manifest():
    return Response(MANIFEST_JSON, mimetype='application/manifest+json')

@app.route('/sw.js')
def sw():
    return Response("self.addEventListener('fetch', function(e) {});", mimetype='application/javascript')

def expand_tiktok_url(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36'}
        r = requests.get(url, allow_redirects=True, timeout=10, headers=headers)
        return r.url.split('?')[0]
    except Exception:
        return url

def fix_tikwm_link(link):
    if not link:
        return ""
    return f"https://www.tikwm.com{link}" if link.startswith("/") else link

def fetch_tiktok(raw_url):
    full_url = expand_tiktok_url(raw_url)
    for test_url in [full_url, raw_url]:
        try:
            res = requests.get("https://www.tikwm.com/api/", params={"url": test_url, "hd": 1}, timeout=12).json()
            if res.get("code") == 0 and res.get("data"):
                d = res["data"]
                formats = []
                if d.get("hdplay"):
                    formats.append({'type': 'mp4', 'label': '1080p Full HD (No Watermark)', 'size': 'HD MP4', 'url': fix_tikwm_link(d["hdplay"])})
                if d.get("play"):
                    formats.append({'type': 'mp4', 'label': '720p HD (No Watermark)', 'size': 'Standard MP4', 'url': fix_tikwm_link(d["play"])})
                if d.get("music"):
                    formats.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': 'Original Audio', 'url': fix_tikwm_link(d["music"])})
                if formats:
                    return {
                        'title': d.get("title") or "TikTok_HD_Video",
                        'thumbnail': fix_tikwm_link(d.get("cover", "")),
                        'formats': formats
                    }
        except Exception:
            continue
    return None

@app.route('/get_formats', methods=['POST'])
def get_formats():
    raw_text = (request.json or {}).get('url', '').strip()
    match = re.search(r'https?://[^\s]+', raw_text)
    if not match:
        return jsonify({'error': '⚠️ সঠিক লিঙ্ক দিন!'}), 400
    url = match.group(0)

    if "tiktok.com" in url:
        tt_data = fetch_tiktok(url)
        if tt_data:
            return jsonify(tt_data)
        return jsonify({'error': '⚠️ TikTok ভিডিওটি প্রাইভেট বা রিজিওন-লকড হতে পারে। অন্য পাবলিক লিঙ্ক দিন।'}), 400

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extractor_args': {'youtube': {'player_client': ['android', 'ios', 'web']}}
    }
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
                        formats_list.append({'type': 'mp4', 'label': lbl, 'size': f"{round(sz/1048576, 1)} MB" if sz else "With Audio", 'url': f_url})

            for f in all_formats:
                h, f_url = f.get('height'), f.get('url')
                if f.get('vcodec') != 'none' and f_url and h in [1080, 720, 480, 360] and f.get('ext') == 'mp4':
                    lbl = f"{h}p HD" if h >= 720 else f"{h}p MP4"
                    if lbl not in seen:
                        seen.add(lbl)
                        sz = f.get('filesize') or f.get('filesize_approx')
                        formats_list.append({'type': 'mp4', 'label': lbl, 'size': f"{round(sz/1048576, 1)} MB" if sz else "HD Video", 'url': f_url})

            if not formats_list and info.get('url'):
                formats_list.append({'type': 'mp4', 'label': 'Best Quality HD MP4', 'size': 'Original HD', 'url': info.get('url')})

            for f in all_formats:
                if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url'):
                    sz = f.get('filesize') or f.get('filesize_approx')
                    formats_list.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': f"{round(sz/1048576, 1)} MB" if sz else "High Quality", 'url': f.get('url')})
                    break

            return jsonify({'title': info.get('title', 'Debjit_Media'), 'thumbnail': info.get('thumbnail', ''), 'formats': formats_list})
    except Exception as e:
        return jsonify({'error': f'⚠️ সমস্যা: {str(e)[:90]}'}), 500

@app.route('/download')
def download():
    media_url = request.args.get('url')
    ext = "mp3" if request.args.get('type') == "mp3" else "mp4"
    title = "".join([c for c in request.args.get('title', 'debjit_media') if c.isalnum() or c in (' ', '-', '_')]).rstrip() or "debjit_media"
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36'}
    req = requests.get(media_url, headers=headers, stream=True)
    return Response(req.iter_content(chunk_size=1048576), content_type="audio/mpeg" if ext == "mp3" else "video/mp4", headers={'Content-Disposition': f'attachment; filename="{title}.{ext}"'})

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
                      
