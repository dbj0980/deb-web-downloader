from flask import Flask, request, jsonify, Response
import yt_dlp
import requests
import os

app = Flask(__name__)

HTML_CODE = """<!DOCTYPE html>
<html lang="bn">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Deb Web Downloader</title>
    <link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;600;700&family=Poppins:wght@500;700&display=swap" rel="stylesheet">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Hind Siliguri', 'Poppins', sans-serif;
            background: radial-gradient(circle at top left, #1e1b4b, #0f172a 60%, #020617);
            color: #f8fafc;
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 18px;
        }
        .card {
            background: rgba(30, 41, 59, 0.7);
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 24px;
            padding: 28px 22px;
            width: 100%;
            max-width: 480px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.7);
            text-align: center;
        }
        .badge {
            display: inline-block;
            background: rgba(56, 189, 248, 0.15);
            color: #38bdf8;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 10px;
            border: 1px solid rgba(56, 189, 248, 0.3);
        }
        h1 {
            font-family: 'Poppins', sans-serif;
            font-size: 26px;
            background: linear-gradient(90deg, #38bdf8, #818cf8, #c084fc);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 6px;
        }
        .subtitle {
            color: #94a3b8;
            font-size: 14px;
            margin-bottom: 22px;
        }
        .platforms {
            display: flex;
            justify-content: center;
            gap: 8px;
            margin-bottom: 18px;
            flex-wrap: wrap;
        }
        .platforms span {
            background: rgba(15, 23, 42, 0.8);
            border: 1px solid #334155;
            padding: 4px 10px;
            border-radius: 8px;
            font-size: 12px;
            color: #cbd5e1;
        }
        .input-box {
            position: relative;
            margin-bottom: 14px;
        }
        input {
            width: 100%;
            padding: 15px 16px;
            border-radius: 14px;
            border: 1.5px solid #334155;
            background: rgba(15, 23, 42, 0.9);
            color: #fff;
            font-size: 15px;
            outline: none;
            transition: 0.3s;
        }
        input:focus {
            border-color: #38bdf8;
            box-shadow: 0 0 15px rgba(56, 189, 248, 0.25);
        }
        .main-btn {
            width: 100%;
            padding: 15px;
            border: none;
            border-radius: 14px;
            background: linear-gradient(135deg, #0284c7, #6366f1);
            color: white;
            font-size: 16px;
            font-weight: 700;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
            box-shadow: 0 8px 20px rgba(2, 132, 199, 0.35);
        }
        .main-btn:active { transform: scale(0.98); }
        #loader {
            display: none;
            margin: 20px 0;
            color: #38bdf8;
            font-weight: 600;
        }
        .spinner {
            width: 32px;
            height: 32px;
            border: 3px solid rgba(56, 189, 248, 0.2);
            border-top-color: #38bdf8;
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 10px;
        }
        @keyframes spin { to { transform: rotate(360deg); } }
        #errorMsg {
            color: #fb7185;
            background: rgba(251, 113, 133, 0.1);
            border: 1px solid rgba(251, 113, 133, 0.3);
            padding: 10px;
            border-radius: 10px;
            margin-top: 14px;
            font-size: 14px;
            display: none;
        }
        #result {
            display: none;
            margin-top: 22px;
            padding-top: 18px;
            border-top: 1px solid rgba(255, 255, 255, 0.1);
        }
        .video-title {
            font-size: 15px;
            font-weight: 600;
            color: #e2e8f0;
            margin-bottom: 12px;
            line-height: 1.4;
        }
        video {
            width: 100%;
            border-radius: 14px;
            background: #000;
            border: 1px solid #334155;
            max-height: 280px;
        }
        .btn-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
            margin-top: 16px;
        }
        .dl-btn {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            padding: 13px 10px;
            border-radius: 12px;
            text-decoration: none;
            font-weight: 700;
            font-size: 14px;
            color: #fff;
            transition: 0.2s;
        }
        .mp4-btn {
            background: linear-gradient(135deg, #10b981, #059669);
            box-shadow: 0 6px 15px rgba(16, 185, 129, 0.3);
        }
        .mp3-btn {
            background: linear-gradient(135deg, #f59e0b, #d97706);
            box-shadow: 0 6px 15px rgba(245, 158, 11, 0.3);
        }
        .dl-btn:active { transform: scale(0.97); }
        .footer {
            margin-top: 24px;
            font-size: 12px;
            color: #64748b;
        }
    </style>
</head>
<body>

<div class="card">
    <div class="badge">HD VIDEO & MP3 STREAMER</div>
    <h1>⚡ Deb Web Downloader</h1>
    <p class="subtitle">যেকোনো ভিডিও লিঙ্ক পেস্ট করে সরাসরি চালান ও সেভ করুন</p>

    <div class="platforms">
        <span>YouTube</span>
        <span>Facebook</span>
        <span>Instagram</span>
        <span>X / Twitter</span>
    </div>

    <div class="input-box">
        <input type="text" id="videoUrl" placeholder="এখানে ভিডিও লিঙ্ক পেস্ট করুন...">
    </div>
    <button class="main-btn" onclick="fetchVideo()">🔍 ভিডিও লোড করুন</button>

    <div id="loader">
        <div class="spinner"></div>
        সেরা কোয়ালিটি খোঁজা হচ্ছে...
    </div>

    <div id="errorMsg"></div>

    <div id="result">
        <div id="videoTitle" class="video-title"></div>
        <video id="videoPlayer" controls playsinline></video>
        <div class="btn-grid">
            <a id="mp4Link" class="dl-btn mp4-btn" href="#">🎬 HD MP4</a>
            <a id="mp3Link" class="dl-btn mp3-btn" href="#">🎵 MP3 অডিও</a>
        </div>
    </div>

    <div class="footer">Created with ❤️ by Debjit Biswas</div>
</div>

<script>
    async function fetchVideo() {
        const url = document.getElementById('videoUrl').value.trim();
        const loader = document.getElementById('loader');
        const result = document.getElementById('result');
        const errorMsg = document.getElementById('errorMsg');

        if (!url) {
            errorMsg.innerText = "⚠️ দয়া করে আগে একটি ভিডিও লিঙ্ক পেস্ট করুন স্যার!";
            errorMsg.style.display = "block";
            return;
        }

        errorMsg.style.display = "none";
        result.style.display = "none";
        loader.style.display = "block";

        try {
            const response = await fetch('/get_video', {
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
                const player = document.getElementById('videoPlayer');
                player.src = data.video_url;
                
                const encodedTitle = encodeURIComponent(data.title);
                document.getElementById('mp4Link').href = "/download?type=mp4&url=" + encodeURIComponent(data.video_url) + "&title=" + encodedTitle;
                document.getElementById('mp3Link').href = "/download?type=mp3&url=" + encodeURIComponent(data.audio_url || data.video_url) + "&title=" + encodedTitle;
                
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

@app.route('/get_video', methods=['POST'])
def get_video():
    data = request.json
    url = data.get('url')
    if not url:
        return jsonify({'error': '⚠️ সঠিক লিঙ্ক দিন!'}), 400

    ydl_opts = {
        'format': 'best[ext=mp4][acodec!=none]/best[acodec!=none]/best',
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
            video_url = info.get('url')
            
            # আলাদা অডিও স্ট্রিম খোঁজা (MP3-এর জন্য)
            audio_url = video_url
            for f in info.get('formats', []):
                if f.get('vcodec') == 'none' and f.get('acodec') != 'none' and f.get('url'):
                    audio_url = f.get('url')
                    break

            return jsonify({
                'title': info.get('title', 'Deb_Social_Video'),
                'video_url': video_url,
                'audio_url': audio_url
            })
    except Exception as e:
        return jsonify({'error': '⚠️ এই লিঙ্কটি লোড করা যাচ্ছে না (প্রাইভেট ভিডিও বা সার্ভার ব্লক হতে পারে)। অন্য লিঙ্ক দিন।'}), 500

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
    
