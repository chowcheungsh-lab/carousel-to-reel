# carousel-to-reel

Turn a social-media carousel into an animated vertical reel — one draft, two outputs.

Built for small NGOs and community teams in Hong Kong who publish infographic
carousels on Instagram/Facebook and want a matching 1080×1920 short video
without a video editor. The background artwork stays still; only the text,
numbers and bars animate in, so the reel looks like the carousel come alive
rather than a generic template video.

## How it works

1. **`anim_slides.py`** renders each slide to an animated MP4 segment from a
   JSON spec: fade-and-rise text, count-up numbers, and bars that grow in
   proportion to their values.
2. **`assemble.py`** concatenates the segments, mixes in per-segment
   narration audio (e.g. Cantonese TTS), and burns in subtitles.

## Requirements

- Python 3.10+
- `ffmpeg` on PATH
- Pillow (`pip install -r requirements.txt`)
- A CJK font for Chinese text (Noto Sans CJK / PingFang / Microsoft YaHei)
- Optional: `edge-tts` for Cantonese narration
  (`pip install edge-tts`, voice `zh-HK-HiuMaanNeural`)

## Quick start

```bash
pip install -r requirements.txt

# 1. Render animated segments from the example spec
python3 anim_slides.py examples/spec.json --out out/

# 2. (Optional) Generate Cantonese narration, one clip per segment
edge-tts --voice zh-HK-HiuMaanNeural --text "第一段旁白" --write-media out/hk1.mp3
edge-tts --voice zh-HK-HiuMaanNeural --text "第二段旁白" --write-media out/hk2.mp3

# 3. Assemble the final reel
python3 assemble.py --segments out/seg1.mp4 out/seg2.mp4 \
    --audio out/hk1.mp3 out/hk2.mp3 --out final.mp4
```

## Spec format

See `examples/spec.json`. Each slide has a `duration`, an optional
`background` image (1080×1920, kept static), and `elements`:

- `text` — fade-and-rise text
- `number` — count-up number with a suffix (use full-width `％` for percent)
- `bar` — bar that grows to `value / max` of its full width

Every element takes `x`, `y`, `delay`, `duration`, and `color`.

## Notes from real use

- Use full-width `％` in subtitles and numbers: ASCII `%` can be treated as
  a variable in ASS subtitles and breaks ffmpeg `drawtext`.
- Feed ffmpeg `rgb24` raw video, not `rgba` — the latter produced corrupt
  output in testing.
- Bar widths must scale with the actual values; equal-length bars for
  unequal numbers mislead viewers.

## 繁體中文簡介

將社交媒體圖文輪播一稿兩出：同一套內容出 5 張圖之餘，再出一條
1080×1920 動畫短片。底圖唔郁，面層文字、數字、統計 bar 逐個動畫出場；
可加廣東話旁白（edge-tts 曉曼）同燒入字幕。為香港小型 NGO 同社區團隊
而寫，唔使剪片軟件都出到 Reel。

## License

MIT — see [LICENSE](LICENSE).
