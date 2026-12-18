"""Đọc mọi câu trong loto/phrases.json thành file mp3 để trang lô tô phát (không cần mạng lúc chơi).

Giọng miễn phí, không cần khoá (giống dự án EzLiveTiktok):
  nu   Microsoft Edge "Đọc to" Hoài My (nữ)     qua thư viện edge-tts
  nam  Microsoft Edge "Đọc to" Nam Minh (nam)
  gg   Google Dịch (nữ)

Chạy:  tools\\voice.cmd            (mọi giọng)
       tools\\voice.cmd nu gg      (chỉ vài giọng)
Chỉ câu mới hoặc câu đã sửa mới được đọc lại; file của câu đã bỏ được xoá.
Kết quả: audio/<giọng>/<mã câu>.mp3, audio/index.json (câu -> file) và số phiên bản cache trong sw.js.
"""
import asyncio
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

import edge_tts

ROOT = pathlib.Path(__file__).resolve().parent.parent  # .../loto
AUDIO = ROOT / "audio"

VOICES = [
    {"id": "nu", "name": "Hoài My (nữ)", "engine": "edge", "edge": "vi-VN-HoaiMyNeural"},
    {"id": "nam", "name": "Nam Minh (nam)", "engine": "edge", "edge": "vi-VN-NamMinhNeural"},
    {"id": "gg", "name": "Google (nữ)", "engine": "google"},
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


# The page (index.html: numText / segs) splits sentences exactly the same way.
def num_text(n: int, ph: dict) -> str:
    t, u = divmod(n, 10)
    tung = f"{D[t]} {D[u]}" if n > 10 and u else ""
    tpl = ph["so"] if tung else ph["so_ngan"]
    return tpl.replace("{chu}", vi(n)).replace("{tung_so}", tung).strip()


def split_so(p: str):
    if "{so}" not in p:
        p = p + " {so}"
    i = p.index("{so}")
    return p[:i].strip(), p[i + 4:].replace("{so}", "").strip()


def all_texts(ph: dict) -> list:
    out = [num_text(n, ph) for n in range(1, 91)]
    for p in ph["cau_ho"] + [ph["nhac_lai"]]:
        out += [x for x in split_so(p) if x]
    out += [ph[k].strip() for k in ("van_moi", "co_nguoi_kinh", "kinh_dung", "kinh_sai", "het_so") if ph[k].strip()]
    return list(dict.fromkeys(out))


def clip_id(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


async def edge(voice: str, text: str) -> bytes:
    last = None
    for attempt in range(1, 13):
        try:
            buf = b""
            async for c in edge_tts.Communicate(text, voice).stream():
                if c["type"] == "audio":
                    buf += c["data"]
            if len(buf) > 500:
                return buf
            last = "âm thanh rỗng"
        except Exception as e:  # Edge hay đóng kết nối, thử lại
            last = f"{type(e).__name__}: {e}"
        await asyncio.sleep(min(4, 0.5 * attempt))
    raise RuntimeError(f"Edge lỗi với {text!r}: {last}")


def google(text: str) -> bytes:
    url = "https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=vi&ttsspeed=1&q=" + urllib.parse.quote(text)
    for attempt in range(1, 6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                buf = r.read()
            if len(buf) > 500:
                return buf
        except Exception:
            pass
        time.sleep(0.6 * attempt)
    raise RuntimeError(f"Google Dịch lỗi với {text!r}")


async def main():
    ph = json.loads((ROOT / "phrases.json").read_text(encoding="utf-8"))
    texts = all_texts(ph)
    want = sys.argv[1:]
    for v in VOICES:
        if want and v["id"] not in want:
            continue
        d = AUDIO / v["id"]
        d.mkdir(parents=True, exist_ok=True)
        made = 0
        try:
            for text in texts:
                f = d / f"{clip_id(text)}.mp3"
                if f.exists() and f.stat().st_size > 0:
                    continue
                f.write_bytes(await edge(v["edge"], text) if v["engine"] == "edge" else google(text))
                made += 1
                print(f"{v['id']}: {text}", flush=True)
                await asyncio.sleep(0.3)  # đừng gửi dồn, dịch vụ miễn phí hay chặn tạm
        except RuntimeError as e:
            print(f"Bỏ qua giọng {v['name']}: {e}")
        print(f"== {v['name']}: đọc mới {made} câu")

    keep = {f"{clip_id(t)}.mp3" for t in texts}
    for v in VOICES:  # drop clips of sentences that were removed or changed
        for f in (AUDIO / v["id"]).glob("*.mp3") if (AUDIO / v["id"]).exists() else []:
            if f.name not in keep:
                f.unlink()

    ready = [v for v in VOICES if all((AUDIO / v["id"] / f"{clip_id(t)}.mp3").exists() for t in texts)]
    index = {"voices": [{"id": v["id"], "name": v["name"]} for v in ready], "clips": {t: clip_id(t) for t in texts}}
    body = json.dumps(index, ensure_ascii=False, indent=1)
    (AUDIO / "index.json").write_text(body, encoding="utf-8")

    # New cache name so phones download the new clips for offline play.
    sw = ROOT / "sw.js"
    tag = hashlib.sha1(body.encode("utf-8")).hexdigest()[:8]
    sw.write_text(re.sub(r'const CACHE = "loto-tet-(v\d+)(?:-[0-9a-f]+)?";', rf'const CACHE = "loto-tet-\1-{tag}";', sw.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Xong: {len(texts)} câu; giọng sẵn sàng: {', '.join(v['name'] for v in ready) or 'chưa có'}")


if __name__ == "__main__":
    asyncio.run(main())
