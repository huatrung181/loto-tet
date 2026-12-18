// Tạo sẵn file giọng đọc lô tô bằng giọng miễn phí, không cần khoá (giống dự án EzLiveTiktok):
//   gg   Google Dịch, tiếng Việt (ổn định, giọng hơi máy)
//   nu   Microsoft Edge "Đọc to" Hoài My (nữ)    \ 12/2026 phần tiếng Việt của Edge đang lỗi
//   nam  Microsoft Edge "Đọc to" Nam Minh (nam)  / (câu dài hơn 1 từ bị ngắt), thử lại sau
// Kết quả đặt vào loto/audio/<giọng>/; chỉ giọng nào đủ hết clip mới được ghi vào audio/index.json.
//
// Cách dùng (một lần, cần mạng):
//   cd loto/tools && npm install && node make_voice.mjs gg        (hoặc: node make_voice.mjs gg nu nam)
// File mp3 được commit cùng web nên lúc chơi không cần mạng.
// Chạy lại chỉ tạo các file còn thiếu; xoá audio/<giọng>/ để tạo lại giọng đó.
import { MsEdgeTTS, OUTPUT_FORMAT } from "msedge-tts";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "audio");

const VOICES = [
  { id: "gg", name: "Google (nữ)", engine: "google" },
  { id: "nu", name: "Hoài My (nữ)", engine: "edge", edge: "vi-VN-HoaiMyNeural" },
  { id: "nam", name: "Nam Minh (nam)", engine: "edge", edge: "vi-VN-NamMinhNeural" },
];

const D = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"];
function vi(n) {
  if (n < 10) return D[n];
  const t = Math.floor(n / 10), u = n % 10;
  const s = t === 1 ? "mười" : D[t] + " mươi";
  if (!u) return s;
  if (u === 1) return s + (t === 1 ? " một" : " mốt");
  if (u === 4) return s + (t === 1 ? " bốn" : " tư");
  if (u === 5) return s + " lăm";
  return s + " " + D[u];
}

// Must stay in the same order as CALLS in index.html (p0..p7).
const CALLS = [
  "Con số tiếp theo là",
  "Bà con dò kỹ nha, con số",
  "Ra rồi ra rồi, con số",
  "Ai đang chờ thì nghe nè, con số",
  "Lồng cầu quay đều, ra con số",
  "Xuân sang phơi phới, con số",
  "Cầm chắc tờ dò, con số",
  "Năm mới phát tài, con số",
];
const EXTRA = {
  start: "Ván mới bắt đầu rồi! Bà con cầm chắc tờ dò nha.",
  kinh: "Có người báo kinh! Chờ người hô kiểm tra nha.",
  ok: "Kinh hợp lệ! Chúc mừng năm mới, phát tài phát lộc!",
  no: "Chưa kinh đâu nha, mình chơi tiếp nào!",
  again: "Nhắc lại, con số",
  end: "Đã ra hết chín mươi số rồi.",
};

const clips = {};
for (let n = 1; n <= 90; n++) {
  const t = Math.floor(n / 10), u = n % 10;
  clips[`n${n}`] = vi(n) + (n > 10 && u ? `. ${D[t]} ${D[u]}.` : ".");
}
CALLS.forEach((text, k) => (clips[`p${k}`] = text));
Object.assign(clips, EXTRA);

const esc = (s) => s.replace(/[<>&"']/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&apos;" })[c]);

async function speak(voice, text) {
  for (let attempt = 1; attempt <= 15; attempt++) {
    const tts = new MsEdgeTTS({ connectionTimeoutMs: 10000, synthesisTimeoutMs: 30000 });
    try {
      await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_48KBITRATE_MONO_MP3);
      const { audioStream } = tts.toStream(esc(text), { rate: "-6%" });
      const chunks = [];
      for await (const c of audioStream) chunks.push(c);
      const buf = Buffer.concat(chunks);
      if (buf.length > 500) return buf;
      throw new Error("âm thanh rỗng");
    } catch (err) {
      if (attempt === 15) throw new Error(`Edge lỗi với "${text}": ${err.message || err}`);
      await new Promise((r) => setTimeout(r, Math.min(4000, 500 * attempt)));
    } finally {
      try { tts.close(); } catch { /* đã đóng */ }
    }
  }
}

// Google Dịch: câu ngắn (< 200 ký tự), không cần khoá.
async function google(text) {
  const url = `https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=vi&ttsspeed=1&q=${encodeURIComponent(text)}`;
  for (let attempt = 1; attempt <= 5; attempt++) {
    try {
      const res = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0" } });
      if (res.ok) {
        const buf = Buffer.from(await res.arrayBuffer());
        if (buf.length > 500) return buf;
      }
    } catch { /* thử lại */ }
    await new Promise((r) => setTimeout(r, 600 * attempt));
  }
  throw new Error(`Google Dịch lỗi với "${text}"`);
}

const want = process.argv.slice(2);
for (const v of VOICES.filter((x) => !want.length || want.includes(x.id))) {
  const dir = path.join(OUT, v.id);
  fs.mkdirSync(dir, { recursive: true });
  try {
    for (const [id, text] of Object.entries(clips)) {
      const f = path.join(dir, `${id}.mp3`);
      if (fs.existsSync(f) && fs.statSync(f).size > 0) continue;
      fs.writeFileSync(f, v.engine === "google" ? await google(text) : await speak(v.edge, text));
      process.stdout.write(`${v.id}/${id} `);
      await new Promise((r) => setTimeout(r, 350)); // đừng gửi dồn, dịch vụ miễn phí hay chặn tạm
    }
  } catch (err) {
    console.error(`\nBỏ qua giọng ${v.name}: ${err.message}`);
  }
}
// Only voices with every clip present go into the index the page reads.
const ready = VOICES.filter((v) => Object.keys(clips).every((id) => fs.existsSync(path.join(OUT, v.id, `${id}.mp3`))));
const index = { voices: ready.map(({ id, name }) => ({ id, name })), clips: Object.keys(clips) };
fs.writeFileSync(path.join(OUT, "index.json"), JSON.stringify(index, null, 1));
console.log(`\nXong: ${index.clips.length} clip; giọng sẵn sàng: ${ready.map((v) => v.name).join(", ") || "chưa có"}`);
