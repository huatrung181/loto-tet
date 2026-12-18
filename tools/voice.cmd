@echo off
rem Đọc lại giọng cho các câu trong phrases.json. Dùng: tools\voice.cmd   hoặc   tools\voice.cmd nu nam gg
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python -m pip install -q --disable-pip-version-check edge-tts==7.4.2
set PYTHONUTF8=1
.venv\Scripts\python make_voice.py %*
