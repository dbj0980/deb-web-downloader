from flask import Flask, request, jsonify
import yt_dlp
import os

app = Flask(__name__)

HTML_CODE = """<!DOCTYPE html>
<html lang="bn">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Deb Web Downloader</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #0f172a, #1e293b);
            color: #fff;
            margin: 0;
            padding: 20px;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            box-sizing: border-box;
        }
        .container {
            background: rgba(30, 41, 59, 0.95);
            padding: 25px;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.5);
            width: 100%;
            max-width: 500px;
            text-align: center;
            border: 1px solid #334155;
        }
        h1 { margin-bottom: 8px; color: #38bdf8; font-size: 24px; }
        p { color: #94a3b8; font-size: 14px; margin-bottom: 20px; }
        .input-group { display: flex; flex-direction: column; gap: 10px; margin-bottom: 15px; }
        input {
            padding: 14px;
            border-radius: 10px;
            border: 1px solid #475569;
            background: #0f172a;
            color: #fff;
            font-size: 15px;
            outline: none;
        }
        input:focus { border-color: #38bdf8; }
        button {
            padding: 14px;
            border: none;
            border-radius: 10px;
            background: #0284c7;
            color: white;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
        }
        button:hover { background: #0369a1; }
        #loader { display: none; color: #38bdf8; margin: 15px 0; font-weight: bold; }
        #result { display: none; margin-top: 20px; }
        video { width: 100%; border-radius: 12px; background: #000; margin-top: 10px; }
        .download-btn {
            display: inline-block;
            margin-top: 15px;
            padding: 12px 25px;
            background: #10b981;
            color: white;
            text-decoration: none;
            border-radius: 10px;
            font-weight: bold;
        }
        .error { color: #f87171; margin-top: 10px; font-size: 14px; }
        .footer { margin-top: 25px; font-size: 12px; color: #64748b; }
    </style>
</head>
<body>
<div class="container">
    <h1>⚡ Deb Web Downloader</h1>
    <p>YouTube, Instagram বা Facebook-এর ভিডিও লিঙ্ক নিচে পেস্ট করুন</p>
    <div class="input-group">
        <input type="text" id="videoUrl" placeholder="এখানে ভিডিও লিঙ্ক পেস্ট করুন...">
        <button onclick="fetchVideo()">ভিডিও চালান</button>
    </div>
    <div id="loader">⏳ ভিডিও লোড হচ্ছে, একটু অপেক্ষা করুন...</div>
    <div id="errorMsg" class="error"></div>
    <div id="result">
        <h3 id="videoTitle" style="font-size: 15px; color: #e2e8f0;"></h3>
        <video id="videoPlayer" controls autoplay playsinline></video>
        <br>
        <a id="downloadLink" class="download-btn" href="#" target="_blank" download>⬇️ ভিডিও ডাউনলোড করুন</a>
    </div>
    <div class="footer">Powered by Debjit Biswas</div>
</div>
<script>
    async function fetchVideo() {
        const url = document.getElementById('videoUrl').value.trim();
        const loader = document.getElementById('loader');
        const result = document.getElementById('result');
        const errorMsg = document.getElementById('errorMsg');
        if (!url) {
            errorMsg.innerText = "আগে একটি লিঙ্ক পেস্ট করুন স্যার!";
            return;
        }
        errorMsg.innerText = "";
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
            } else {
                document.getElementById('videoTitle').innerText = data.title;
                const player = document.getElementById('videoPlayer');
                player.src = data.video_url;
                document.getElementById('downloadLink').href = data.video_url;
                result.style.display = "block";
            }
        } catch (err) {
            loader.style.display = "none";
            errorMsg.innerText = "সার্ভারের সাথে সংযোগ করা যাচ্ছে না!";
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
        return jsonify({'error': 'দয়া করে একটি সঠিক লিঙ্ক দিন!'}), 400
    ydl_opts = {
        'format': 'best[ext=mp4]/best',
        'quiet': True,
        'no_warnings': True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return jsonify({
                'title': info.get('title', 'Social Video'),
                'video_url': info.get('url')
            })
    except Exception:
        return jsonify({'error': 'ভিডিওটি লোড করা সম্ভব হয়নি। অন্য লিঙ্ক চেষ্টা করুন।'}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
    
