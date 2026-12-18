"""Tạo sẵn file giọng đọc lô tô bằng Azure Speech (vi-VN), đặt vào loto/audio/.

Cách dùng:
  1. Tạo file E:/AiProject/TeT/.azure-speech.env (nằm NGOÀI repo) với 2 dòng:
        AZURE_SPEECH_KEY=<key 1 của Speech resource>
        AZURE_SPEECH_REGION=southeastasia
  2. python tools/make_voice.py
Chỉ chạy một lần; file mp3 được commit cùng web nên lúc chơi không cần mạng.
"""
import json
import os
import pathlib
import sys
import time
import urllib.request
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent          # .../loto
ENV = ROOT.parent / ".azure-speech.env"                        # .../TeT/.azure-speech.env
OUT = ROOT / "audio"

VOICES = [
    {"id": "nu", "name": "Hoài My (nữ)", "azure": "vi-VN-HoaiMyNeural"},
    {"id": "nam", "name": "Nam Minh (nam)", "azure": "vi-VN-NamMinhNeural"},
]

D = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def vi(n: int) -> str:
    if n < 10:
        return D[n]
    t, u = divmod(n, 10)
    s = "mười" if t == 1 else D[t] + " mươi"
    if u == 0:
        return s
    if u == 1:
        return s + (" một" if t == 1 else " mốt")
    if u == 4:
        return s + (" bốn" if t == 1 else " tư")
    if u == 5:
        return s + " lăm"
    return s + " " + D[u]


# Must stay in the same order as CALLS in index.html (p0..p7).
CALLS = [
    "Con số tiếp theo là",
    "Bà con dò kỹ nha, con số",
    "Ra rồi ra rồi, con số",
    "Ai đang chờ thì nghe nè, con số",
    "Lồng cầu quay đều, ra con số",
    "Xuân sang phơi phới, con số",
    "Cầm chắc tờ dò, con số",
    "Năm mới phát tài, con số",
]

EXTRA = {
    "start": "Ván mới bắt đầu rồi! Bà con cầm chắc tờ dò nha.",
    "kinh": "Có người báo kinh! Chờ người hô kiểm tra nha.",
    "ok": "Kinh hợp lệ! Chúc mừng năm mới, phát tài phát lộc!",
    "no": "Chưa kinh đâu nha, mình chơi tiếp nào!",
    "again": "Nhắc lại, con số",
    "end": "Đã ra hết chín mươi số rồi.",
}


def clips():
    out = {}
    for n in range(1, 91):
        t, u = divmod(n, 10)
        ssml = escape(vi(n))
        if n > 10 and u:
            ssml += f'<break time="280ms"/>{D[t]} {D[u]}'
        out[f"n{n}"] = ssml
    for k, text in enumerate(CALLS):
        out[f"p{k}"] = escape(text)
    for k, text in EXTRA.items():
        out[k] = escape(text)
    return out


def load_env():
    key = os.environ.get("AZURE_SPEECH_KEY")
    region = os.environ.get("AZURE_SPEECH_REGION")
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"')
                if k == "AZURE_SPEECH_KEY":
                    key = key or v
                if k == "AZURE_SPEECH_REGION":
                    region = region or v
    if not key or not region:
        sys.exit(f"Thiếu AZURE_SPEECH_KEY / AZURE_SPEECH_REGION (đặt trong {ENV})")
    return key, region


def tts(key, region, voice, body):
    ssml = (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="vi-VN">'
        f'<voice name="{voice}"><prosody rate="-6%">{body}</prosody></voice></speak>'
    )
    req = urllib.request.Request(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        data=ssml.encode("utf-8"),
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
            "User-Agent": "loto-tet-voice-builder",
        },
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 4:      # free tier rate limit
                time.sleep(2 + attempt * 2)
                continue
            raise SystemExit(f"Azure trả lỗi {e.code}: {e.read()[:200]!r}")


def main():
    key, region = load_env()
    items = clips()
    for v in VOICES:
        d = OUT / v["id"]
        d.mkdir(parents=True, exist_ok=True)
        for cid, body in items.items():
            f = d / f"{cid}.mp3"
            if f.exists() and f.stat().st_size > 0:
                continue
            f.write_bytes(tts(key, region, v["azure"], body))
            print(v["id"], cid, f.stat().st_size, "bytes")
            time.sleep(0.15)
    index = {"voices": [{"id": v["id"], "name": v["name"]} for v in VOICES], "clips": list(items)}
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Xong:", len(items), "clip x", len(VOICES), "giọng ->", OUT)


if __name__ == "__main__":
    main()
