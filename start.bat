@echo off
title Deb Web Downloader
echo ==========================================
echo     Starting Deb Web Downloader...
echo ==========================================
echo.
echo Installing required packages (First time only)...
pip install flask yt-dlp gunicorn >nul 2>&1
echo.
echo Opening browser at http://127.0.0.1:5000
start http://127.0.0.1:5000
python app.py
pause
