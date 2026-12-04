from flask import Flask, request, jsonify, Response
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
  "icons": [
    {
      "src": "https://cdn-icons-png.flaticon.com/512/724/724933.png",
      "sizes": "512x512",
      "type": "image/png"
    }
  ],
  "share_target": {
    "action": "/",
    "method": "GET",
    "params": {
      "title": "title",
      "text": "text",
      "url": "url"
    }
  }
}"""

SW_JS = """self.addEventListener('fetch', function(event) {});"""

HTML_CODE = """<!DOCTYPE html>
<html lang="bn">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Deb Web Downloader</title>
    <link rel="manifest" href="/manifest.json">
    <meta name="theme-color" content="#0284c7">
    <link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;600;700&family=Poppins:wght@600;700&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Hind Siliguri', 'Poppins', sans-serif;
            background: radial-gradient(circle at top left, #1e1b4b, #0f172a 55%, #020617);
            color: #f8fafc;
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 16px;
        }
        .card {
            background: rgba(30, 41, 59, 0.85);
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 24px;
            padding: 26px 20px;
            width: 100%;
            max-width: 480px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.75);
            text-align: center;
        }
        .badge {
            display: inline-block;
            background: rgba(56, 189, 248, 0.15);
            color: #38bdf8;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.5px;
            margin-bottom: 8px;
            border: 1px solid rgba(56, 189, 248, 0.3);
        }
        h1 {
            font-family: 'Poppins', sans-serif;
            font-size: 25px;
            background: linear-gradient(90deg, #38bdf8, #818cf8, #c084fc);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 6px;
        }
        .subtitle {
            color: #94a3b8;
            font-size: 14px;
            margin-bottom: 18px;
        }
        .input-group {
            position: relative;
            margin-bottom: 12px;
        }
        input {
            width: 100%;
            padding: 14px 45px 14px 16px;
            border-radius: 14px;
            border: 1.5px solid #334155;
            background: rgba(15, 23, 42, 0.95);
            color: #fff;
            font-size: 15px;
            outline: none;
            transition: 0.3s;
        }
        input:focus {
            border-color: #38bdf8;
            box-shadow: 0 0 15px rgba(56, 189, 248, 0.25);
        }
        .clear-btn {
            position: absolute;
            right: 12px;
            top: 50%;
            transform: translateY(-50%);
            background: #334155;
            color: #cbd5e1;
            border: none;
            width: 24px;
            height: 24px;
            border-radius: 50%;
            font-size: 12px;
            cursor: pointer;
            display: none;
        }
        .main-btn {
            width: 100%;
            padding: 14px;
            border: none;
            border-radius: 14px;
            background: linear-gradient(135deg, #0284c7, #6366f1);
            color: white;
            font-size: 16px;
            font-weight: 700;
            cursor: pointer;
            box-shadow: 0 8px 20px rgba(2, 132, 199, 0.35);
            transition: 0.2s;
        }
        .main-btn:active { transform: scale(0.98); }
        #loader {
            display: none;
            margin: 22px 0;
            color: #38bdf8;
            font-weight: 600;
            font-size: 14px;
        }
        .spinner {
            width: 34px;
            height: 34px;
            border: 3px solid rgba(56, 189, 248, 0.2);
            border-top-color: #38bdf8;
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 10px;
        }
        @keyframes spin { to { transform: rotate(360deg); } }
        #errorMsg {
            color: #fb7185;
            background: rgba(251, 113, 133, 0.12);
            border: 1px solid rgba(251, 113, 133, 0.3);
            padding: 11px;
            border-radius: 12px;
            margin-top: 14px;
            font-size: 14px;
            display: none;
        }
        #result {
            display: none;
            margin-top: 20px;
            padding-top: 16px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            text-align: left;
        }
        .media-card {
            display: flex;
            gap: 12px;
            align-items: center;
            background: rgba(15, 23, 42, 0.8);
            padding: 10px;
            border-radius: 14px;
            border: 1px solid #334155;
            margin-bottom: 16px;
        }
        .thumb {
            width: 96px;
            height: 64px;
            object-fit: cover;
            border-radius: 10px;
            background: #1e293b;
            flex-shrink: 0;
        }
        .video-title {
            font-size: 14px;
            font-weight: 600;
            color: #f1f5f9;
            line-height: 1.35;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }
        .section-title {
            font-size: 12px;
            color: #94a3b8;
            font-weight: 700;
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 0.6px;
        }
        .quality-list {
            display: flex;
            flex-direction: column;
            gap: 9px;
        }
        .q-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: rgba(15, 23, 42, 0.9);
            border: 1px solid #334155;
            padding: 11px 14px;
            border-radius: 13px;
            text-decoration: none;
            color: #fff;
            transition: 0.2s;
        }
        .q-row:hover {
            border-color: #38bdf8;
            background: rgba(56, 189, 248, 0.1);
        }
        .q-row:active { transform: scale(0.98); }
        .q-info {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .tag {
            padding: 4px 10px;
            border-radius: 7px;
            font-size: 12px;
            font-weight: 700;
        }
        .tag-mp4 {
            background: rgba(16, 185, 129, 0.18);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.4);
        }
        .tag-mp3 {
            background: rgba(245, 158, 11, 0.18);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.4);
        }
        .size-text {
            font-size: 12px;
            color: #94a3b8;
            font-weight: 600;
        }
        .dl-pill {
            background: linear-gradient(135deg, #0284c7, #2563eb);
            color: #fff;
            padding: 6px 13px;
            border-radius: 8px;
            font-size: 12px;
            font-weight: 700;
        }
        .footer {
            margin-top: 22px;
            font-size: 12px;
            color: #64748b;
            text-align: center;
        }
    </style>
</head>
<body>

<div class="card">
    <div class="badge">DIRECT SHARE • HD MP4 & MP3</div>
    <h1>⚡ Deb Web Downloader</h1>
    <p class="subtitle">যেকোনো অ্যাপ থেকে Share করুন বা লিঙ্ক পেস্ট করে কোয়ালিটি বেছে নিন</p>

    <div class="input-group">
        <input type="text" id="videoUrl" placeholder="এখানে ভিডিও লিঙ্ক পেস্ট করুন..." oninput="toggleClear()">
        <button id="clearBtn" class="clear-btn" onclick="clearInput()">✕</button>
    </div>
    <button class="main-btn" onclick="fetchFormats()">⬇️ ডাউনলোড অপশন দেখুন</button>

    <div id="loader">
        <div class="spinner"></div>
        সব কোয়ালিটি লোড হচ্ছে, একটু অপেক্ষা করুন...
    </div>

    <div id="errorMsg"></div>

    <div id="result">
        <div class="media-card">
            <img id="videoThumb" class="thumb" src="" alt="Thumbnail">
            <div id="videoTitle" class="video-title"></div>
        </div>
        <div class="section-title">পছন্দের কোয়ালিটি সিলেক্ট করুন:</div>
        <div id="qualityList" class="quality-list"></div>
    </div>

    <div class="footer">Powered by Debjit Biswas</div>
</div>

<script>
    if ('serviceWorker' in navigator) {
        navigator.serviceWorker.register('/sw.js');
    }

    function toggleClear() {
        const val = document.getElementById('videoUrl').value;
        document.getElementById('clearBtn').style.display = val ? 'block' : 'none';
    }

    function clearInput() {
        document.getElementById('videoUrl').value = '';
        toggleClear();
        document.getElementById('result').style.display = 'none';
        document.getElementById('errorMsg').style.display = 'none';
    }

    window.addEventListener('DOMContentLoaded', () => {
        const params = new URLSearchParams(window.location.search);
        const sharedText = params.get('url') || params.get('text') || '';
        const urlMatch = sharedText.match(/https?:\/\/[^\s]+/);
        if (urlMatch) {
            document.getElementById('videoUrl').value = urlMatch[0];
            toggleClear();
            fetchFormats();
        }
    });

    async function fetchFormats() {
        const url = document.getElementById('videoUrl').value.trim();
        const loader = document.getElementById('loader');
        const result = document.getElementById('result');
        const errorMsg = document.getElementById('errorMsg');
        const qualityList = document.getElementById('qualityList');

        if (!url) {
            errorMsg.innerText = "⚠️ দয়া করে আগে একটি লিঙ্ক পেস্ট করুন স্যার!";
            errorMsg.style.display = "block";
            return;
        }

        errorMsg.style.display = "none";
        result.style.display = "none";
        loader.style.display = "block";

        try {
            const response = await fetch('/get_formats', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url })
            });
            const data = await response.json();
            loader.style.display = "none";

            if (data.error) {
                errorMsg.innerText = data.error;
                errorMsg.style.display = "block";
            } else {
                document.getElementById('videoTitle').innerText = data.title;
                document.getElementById('videoThumb').src = data.thumbnail || 'https://cdn-icons-png.flaticon.com/512/724/724933.png';
                qualityList.innerHTML = "";
                const encodedTitle = encodeURIComponent(data.title);

                data.formats.forEach(item => {
                    const dlHref = `/download?type=${item.type}&url=${encodeURIComponent(item.url)}&title=${encodedTitle}`;
                    const tagClass = item.type === 'mp3' ? 'tag-mp3' : 'tag-mp4';
                    const icon = item.type === 'mp3' ? '🎵' : '🎬';

                    qualityList.innerHTML += `
                        <a class="q-row" href="${dlHref}">
                            <div class="q-info">
                                <span class="tag ${tagClass}">${icon} ${item.label}</span>
                                <span class="size-text">${item.size}</span>
                            </div>
                            <span class="dl-pill">⬇️ Download</span>
                        </a>
                    `;
                });

                result.style.display = "block";
            }
        } catch (err) {
            loader.style.display = "none";
            errorMsg.innerText = "⚠️ সার্ভারের সাথে সংযোগ করা যাচ্ছে না!";
            errorMsg.style.display = "block";
        }
    }
</script>
</body>
</html>"""

@app.route('/')
def home():
    return HTML_CODE

@app.route('/manifest.json')
def manifest():
    return Response(MANIFEST_JSON, mimetype='application/manifest+json')

@app.route('/sw.js')
def sw():
    return Response(SW_JS, mimetype='application/javascript')

@app.route('/get_formats', methods=['POST'])
def get_formats():
    data = request.json
    url = data.get('url')
    if not url:
        return jsonify({'error': '⚠️ সঠিক লিঙ্ক দিন!'}), 400

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'ios', 'web']
            }
        }
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats_list = []
            seen_heights = set()

            all_formats = info.get('formats', [])
            all_formats.sort(key=lambda x: x.get('height') or 0, reverse=True)

            for f in all_formats:
                vcodec = f.get('vcodec', 'none')
                acodec = f.get('acodec', 'none')
                height = f.get('height')
                f_url = f.get('url')

                if vcodec != 'none' and acodec != 'none' and f_url and height:
                    if height not in seen_heights:
                        seen_heights.add(height)
                        filesize = f.get('filesize') or f.get('filesize_approx')
                        size_str = f"{round(filesize / (1024*1024), 1)} MB" if filesize else "MP4 Video"
                        formats_list.append({
                            'type': 'mp4',
                            'label': f"{height}p HD" if height >= 720 else f"{height}p",
                            'size': size_str,
                            'url': f_url
                        })

            if not formats_list and info.get('url'):
                formats_list.append({
                    'type': 'mp4',
                    'label': 'Best Quality MP4',
                    'size': 'Auto HD',
                    'url': info.get('url')
                })

            audio_added = False
            for f in all_formats:
                if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url'):
                    filesize = f.get('filesize') or f.get('filesize_approx')
                    size_str = f"{round(filesize / (1024*1024), 1)} MB" if filesize else "High Quality"
                    formats_list.append({
                        'type': 'mp3',
                        'label': 'MP3 Audio',
                        'size': size_str,
                        'url': f.get('url')
                    })
                    audio_added = True
                    break

            if not audio_added and formats_list:
                formats_list.append({
                    'type': 'mp3',
                    'label': 'MP3 Audio',
                    'size': 'Audio Track',
                    'url': formats_list[0]['url']
                })

            return jsonify({
                'title': info.get('title', 'Deb_Social_Media'),
                'thumbnail': info.get('thumbnail', ''),
                'formats': formats_list
            })
    except Exception:
        return jsonify({'error': '⚠️ এই লিঙ্কটির কোয়ালিটি লোড করা যাচ্ছে না। অন্য লিঙ্ক চেষ্টা করুন।'}), 500

@app.route('/download')
def download():
    media_url = request.args.get('url')
    media_type = request.args.get('type', 'mp4')
    title = request.args.get('title', 'deb_media')
    safe_title = "".join([c for c in title if c.isalnum() or c in (' ', '-', '_')]).rstrip() or "deb_media"
    ext = "mp3" if media_type == "mp3" else "mp4"
    content_type = "audio/mpeg" if media_type == "mp3" else "video/mp4"

    req = requests.get(media_url, stream=True)
    return Response(
        req.iter_content(chunk_size=1024*1024),
        content_type=content_type,
        headers={'Content-Disposition': f'attachment; filename="{safe_title}.{ext}"'}
    )

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
            
