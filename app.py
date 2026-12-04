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
  "theme_color": "#0ea5e9",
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
    <title>Deb Web Downloader | Debjit Biswas</title>
    <link rel="manifest" href="/manifest.json">
    <meta name="theme-color" content="#020617">
    <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@700;900&family=Hind+Siliguri:wght@400;600;700&family=Poppins:wght@500;600;700;800&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Hind Siliguri', 'Poppins', sans-serif;
            background: #020617;
            background-image: 
                radial-gradient(circle at 15% 15%, rgba(56, 189, 248, 0.16), transparent 40%),
                radial-gradient(circle at 85% 85%, rgba(168, 85, 247, 0.18), transparent 45%),
                radial-gradient(circle at 50% 50%, #0f172a, #020617);
            color: #f8fafc;
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 16px;
            position: relative;
            overflow-x: hidden;
        }

        /* ব্যাকগ্রাউন্ড প্রিমিয়াম ওয়াটারমার্ক */
        .bg-watermark {
            position: fixed;
            inset: 0;
            display: flex;
            flex-direction: column;
            justify-content: space-around;
            align-items: center;
            pointer-events: none;
            z-index: 0;
            user-select: none;
            overflow: hidden;
        }
        .bg-watermark span {
            font-family: 'Cinzel', 'Poppins', sans-serif;
            font-size: clamp(34px, 9vw, 82px);
            font-weight: 900;
            letter-spacing: 10px;
            text-transform: uppercase;
            color: rgba(255, 255, 255, 0.032);
            white-space: nowrap;
            transform: rotate(-16deg);
            text-shadow: 0 0 30px rgba(56, 189, 248, 0.06);
        }

        .card {
            position: relative;
            z-index: 1;
            background: rgba(15, 23, 42, 0.72);
            backdrop-filter: blur(24px);
            -webkit-backdrop-filter: blur(24px);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-top: 1px solid rgba(56, 189, 248, 0.45);
            border-radius: 28px;
            padding: 30px 22px;
            width: 100%;
            max-width: 480px;
            box-shadow: 
                0 30px 60px -15px rgba(0, 0, 0, 0.85),
                0 0 40px rgba(56, 189, 248, 0.08);
            text-align: center;
        }
        .prime-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: linear-gradient(90deg, rgba(245, 158, 11, 0.15), rgba(56, 189, 248, 0.15));
            color: #fbbf24;
            padding: 5px 14px;
            border-radius: 30px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 1px;
            margin-bottom: 10px;
            border: 1px solid rgba(251, 191, 36, 0.35);
            box-shadow: 0 0 15px rgba(245, 158, 11, 0.15);
        }
        h1 {
            font-family: 'Poppins', sans-serif;
            font-size: 27px;
            font-weight: 800;
            background: linear-gradient(135deg, #ffffff 10%, #38bdf8 50%, #c084fc 90%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 6px;
            letter-spacing: -0.3px;
        }
        .subtitle {
            color: #94a3b8;
            font-size: 13.5px;
            margin-bottom: 16px;
        }
        .platforms {
            display: flex;
            justify-content: center;
            gap: 6px;
            margin-bottom: 18px;
            flex-wrap: wrap;
        }
        .platforms span {
            background: rgba(30, 41, 59, 0.7);
            border: 1px solid rgba(148, 163, 184, 0.2);
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: 600;
            color: #e2e8f0;
        }
        .input-group {
            position: relative;
            margin-bottom: 14px;
        }
        input {
            width: 100%;
            padding: 15px 46px 15px 18px;
            border-radius: 16px;
            border: 1.5px solid rgba(71, 85, 105, 0.6);
            background: rgba(2, 6, 23, 0.85);
            color: #fff;
            font-size: 15px;
            outline: none;
            transition: all 0.3s ease;
        }
        input:focus {
            border-color: #38bdf8;
            box-shadow: 0 0 20px rgba(56, 189, 248, 0.25);
        }
        .clear-btn {
            position: absolute;
            right: 13px;
            top: 50%;
            transform: translateY(-50%);
            background: rgba(51, 65, 85, 0.9);
            color: #f8fafc;
            border: none;
            width: 25px;
            height: 25px;
            border-radius: 50%;
            font-size: 12px;
            cursor: pointer;
            display: none;
        }
        .main-btn {
            width: 100%;
            padding: 15px;
            border: none;
            border-radius: 16px;
            background: linear-gradient(135deg, #0ea5e9, #6366f1, #8b5cf6);
            color: white;
            font-size: 16px;
            font-weight: 700;
            cursor: pointer;
            box-shadow: 0 10px 25px rgba(99, 102, 241, 0.4);
            transition: all 0.25s ease;
            letter-spacing: 0.3px;
        }
        .main-btn:hover {
            box-shadow: 0 12px 30px rgba(56, 189, 248, 0.5);
            transform: translateY(-1px);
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
            width: 36px;
            height: 36px;
            border: 3px solid rgba(56, 189, 248, 0.15);
            border-top-color: #38bdf8;
            border-right-color: #c084fc;
            border-radius: 50%;
            animation: spin 0.75s linear infinite;
            margin: 0 auto 10px;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        #errorMsg {
            color: #fda4af;
            background: rgba(244, 63, 94, 0.14);
            border: 1px solid rgba(244, 63, 94, 0.35);
            padding: 12px;
            border-radius: 14px;
            margin-top: 15px;
            font-size: 13.5px;
            display: none;
        }
        #result {
            display: none;
            margin-top: 22px;
            padding-top: 18px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
            text-align: left;
            animation: fadeIn 0.4s ease;
        }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }

        .media-card {
            display: flex;
            gap: 12px;
            align-items: center;
            background: rgba(2, 6, 23, 0.75);
            padding: 11px;
            border-radius: 16px;
            border: 1px solid rgba(56, 189, 248, 0.25);
            margin-bottom: 16px;
        }
        .thumb {
            width: 98px;
            height: 66px;
            object-fit: cover;
            border-radius: 11px;
            background: #1e293b;
            flex-shrink: 0;
            border: 1px solid rgba(255,255,255,0.1);
        }
        .video-title {
            font-size: 14px;
            font-weight: 600;
            color: #f8fafc;
            line-height: 1.4;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }
        .section-title {
            font-size: 12px;
            color: #38bdf8;
            font-weight: 700;
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 0.8px;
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
            background: rgba(2, 6, 23, 0.85);
            border: 1px solid rgba(71, 85, 105, 0.45);
            padding: 12px 14px;
            border-radius: 14px;
            text-decoration: none;
            color: #fff;
            transition: all 0.2s ease;
        }
        .q-row:hover {
            border-color: #38bdf8;
            background: rgba(56, 189, 248, 0.12);
            transform: translateX(3px);
        }
        .q-row:active { transform: scale(0.98); }
        .q-info {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .tag {
            padding: 4px 10px;
            border-radius: 8px;
            font-size: 12px;
            font-weight: 700;
        }
        .tag-mp4 {
            background: rgba(16, 185, 129, 0.16);
            color: #34d399;
            border: 1px solid rgba(16, 185, 129, 0.4);
        }
        .tag-mp3 {
            background: rgba(245, 158, 11, 0.16);
            color: #fbbf24;
            border: 1px solid rgba(245, 158, 11, 0.4);
        }
        .size-text {
            font-size: 12px;
            color: #94a3b8;
            font-weight: 600;
        }
        .dl-pill {
            background: linear-gradient(135deg, #0ea5e9, #3b82f6);
            color: #fff;
            padding: 6px 14px;
            border-radius: 9px;
            font-size: 12px;
            font-weight: 700;
            box-shadow: 0 4px 12px rgba(14, 165, 233, 0.3);
        }
        .footer {
            margin-top: 24px;
            padding-top: 14px;
            border-top: 1px solid rgba(255, 255, 255, 0.08);
            font-size: 12px;
            color: #94a3b8;
            letter-spacing: 0.5px;
        }
        .footer strong {
            background: linear-gradient(90deg, #38bdf8, #fbbf24);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 800;
        }
    </style>
</head>
<body>

<div class="bg-watermark">
    <span>DEBJIT BISWAS</span>
    <span>DEBJIT BISWAS</span>
    <span>DEBJIT BISWAS</span>
</div>

<div class="card">
    <div class="prime-pill">👑 PRIME EDITION • ULTRA HD</div>
    <h1>⚡ Deb Web Downloader</h1>
    <p class="subtitle">যেকোনো ভিডিও লিঙ্ক শেয়ার বা পেস্ট করে পছন্দের কোয়ালিটি বেছে নিন</p>

    <div class="platforms">
        <span>TikTok HD</span>
        <span>YouTube</span>
        <span>Instagram</span>
        <span>Facebook</span>
    </div>

    <div class="input-group">
        <input type="text" id="videoUrl" placeholder="এখানে ভিডিও লিঙ্ক পেস্ট করুন..." oninput="toggleClear()">
        <button id="clearBtn" class="clear-btn" onclick="clearInput()">✕</button>
    </div>
    <button class="main-btn" onclick="fetchFormats()">⬇️ ডাউনলোড অপশন দেখুন</button>

    <div id="loader">
        <div class="spinner"></div>
        সব HD কোয়ালিটি খোঁজা হচ্ছে...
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

    <div class="footer">Designed & Owned by <strong>DEBJIT BISWAS</strong></div>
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
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36',
            'Referer': 'https://www.tiktok.com/'
        },
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'ios', 'web']
            },
            'tiktok': {
                'api_hostname': 'api16-normal-c-useast1a.tiktokv.com'
            }
        }
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats_list = []
            seen_labels = set()

            all_formats = info.get('formats', [])
            all_formats.sort(key=lambda x: x.get('height') or 0, reverse=True)

            # ১. অডিও+ভিডিও যুক্ত MP4 ফরম্যাটগুলো নেওয়া
            for f in all_formats:
                vcodec = f.get('vcodec', 'none')
                acodec = f.get('acodec', 'none')
                height = f.get('height')
                f_url = f.get('url')

                if vcodec != 'none' and acodec != 'none' and f_url and height:
                    if "watermark" in str(f.get('format_note', '')).lower():
                        continue
                    label = f"{height}p HD" if height >= 720 else f"{height}p MP4"
                    if label not in seen_labels:
                        seen_labels.add(label)
                        filesize = f.get('filesize') or f.get('filesize_approx')
                        size_str = f"{round(filesize / (1024*1024), 1)} MB" if filesize else "With Audio"
                        formats_list.append({
                            'type': 'mp4',
                            'label': label,
                            'size': size_str,
                            'url': f_url
                        })

            # ২. হাই কোয়ালিটি (1080p/720p/480p/360p) আলাদা ভিডিও স্ট্রিম থাকলেও লিস্টে দেখানো
            for f in all_formats:
                vcodec = f.get('vcodec', 'none')
                height = f.get('height')
                f_url = f.get('url')
                ext = f.get('ext', '')

                if vcodec != 'none' and f_url and height and ext == 'mp4':
                    label = f"{height}p HD" if height >= 720 else f"{height}p MP4"
                    if label not in seen_labels and height in [1080, 720, 480, 360]:
                        seen_labels.add(label)
                        filesize = f.get('filesize') or f.get('filesize_approx')
                        size_str = f"{round(filesize / (1024*1024), 1)} MB" if filesize else "HD Video"
                        formats_list.append({
                            'type': 'mp4',
                            'label': label,
                            'size': size_str,
                            'url': f_url
                        })

            # ৩. ডিফল্ট সেরা কোয়ালিটি ব্যাকআপ
            if not formats_list and info.get('url'):
                formats_list.append({
                    'type': 'mp4',
                    'label': 'Best Quality HD MP4',
                    'size': 'Original HD',
                    'url': info.get('url')
                })

            # ৪. MP3 অডিও অপশন
            audio_added = False
            for f in all_formats:
                if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url'):
                    filesize = f.get('filesize') or f.get('filesiz
