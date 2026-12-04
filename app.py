from flask import Flask, render_template, request, jsonify, Response
import yt_dlp
import requests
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

def resolve_url(url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36'}
        r = requests.head(url, allow_redirects=True, timeout=8, headers=headers)
        return r.url
    except Exception:
        return url

def get_tiktok_data(url):
    try:
        res = requests.post("https://www.tikwm.com/api/", data={"url": url, "hd": 1}, timeout=10).json()
        if res.get("code") == 0 and res.get("data"):
            d = res["data"]
            formats = []
            if d.get("hdplay"):
                formats.append({'type': 'mp4', 'label': '1080p Full HD (No Watermark)', 'size': 'HD MP4', 'url': d["hdplay"]})
            if d.get("play"):
                formats.append({'type': 'mp4', 'label': '720p HD (No Watermark)', 'size': 'Standard MP4', 'url': d["play"]})
            if d.get("music"):
                formats.append({'type': 'mp3', 'label': 'MP3 Audio', 'size': 'Original Sound', 'url': d["music"]})
            if formats:
                return {'title': d.get("title") or "TikTok_HD_Video", 'thumbnail': d.get("cover", ""), 'formats': formats}
    except Exception:
        pass
    return None

@app.route('/get_formats', methods=['POST'])
def get_formats():
    raw_url = (request.json or {}).get('url', '').strip()
    if not raw_url:
        return jsonify({'error': '⚠️ সঠিক লিঙ্ক দিন!'}), 400

    url = resolve_url(raw_url)

    # TikTok লিঙ্ক হলে বিশেষ HD ইঞ্জিন ব্যবহার করা
    if "tiktok.com" in url or "tiktok.com" in raw_url:
        tt_data = get_tiktok_data(raw_url)
        if tt_data:
            return jsonify(tt_data)

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36',
            'Referer': 'https://www.tiktok.com/'
        },
        'extractor_args': {
            'youtube': {'player_client': ['android', 'ios', 'web']},
            'tiktok': {'api_hostname': 'api16-normal-c-useast1a.tiktokv.com'}
        }
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats_list, seen = [], set()
            all_formats = sorted(info.get('formats', []), key=lambda x: x.get('height') or 0, reverse=True)

            for f in all_formats:
                h, f_url = f.get('height'), f.get('url')
                if f.get('vcodec') != 'none' and f.get('acodec') != 'none' and f_url and h:
                    if "watermark" in str(f.get('format_note', '')).lower():
                        continue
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
    except Exception:
        return jsonify({'error': '⚠️ এই লিঙ্কটি লোড করা যাচ্ছে না। অন্য লিঙ্ক চেষ্টা করুন।'}), 500

@app.route('/download')
def download():
    media_url = request.args.get('url')
    ext = "mp3" if request.args.get('type') == "mp3" else "mp4"
    title = "".join([c for c in request.args.get('title', 'debjit_media') if c.isalnum() or c in (' ', '-', '_')]).rstrip() or "debjit_media"
    headers = {'User-Agent': 'Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36'}
    req = requests.get(media_url, headers=headers, stream=True)
    return Response(req.iter_content(chunk_size=1048576), content_type="audio/mpeg" if ext == "mp3" else "video/mp4", headers={'Content-Disposition': f'attachment; filename="{title}.{ext}"'})

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
                      
