from flask import Flask, render_template, request, jsonify
import yt_dlp
import os

app = Flask(__name__)

@app.route('/')
def home():
    return render_template('index.html')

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
            video_url = info.get('url')
            title = info.get('title', 'Social Video')
            thumbnail = info.get('thumbnail', '')
            return jsonify({
                'title': title,
                'video_url': video_url,
                'thumbnail': thumbnail
            })
    except Exception as e:
        return jsonify({'error': 'ভিডিওটি লোড করা সম্ভব হয়নি। অন্য লিঙ্ক চেষ্টা করুন।'}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
