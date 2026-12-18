#!/usr/bin/env python3
"""
anim_slides.py — 輪播轉動畫短片：拆圖層逐幀渲染

原則（WORKFLOW.md）：
- 底圖固定唔郁，面層文字／數字／統計圖先至動畫 show
- 淡入升起、數字 count-up、bar 逐行拉長（闊度要跟數值比例）
- 出 1080x1920，逐段 mp4，之後由 assemble.py 合成

用法：
    python3 anim_slides.py spec.json --out outdir

spec.json 格式：
{
  "width": 1080, "height": 1920, "fps": 30,
  "slides": [
    {
      "duration": 5.0,
      "background": "slide1.png",          // 1080x1920 底圖，固定唔郁
      "elements": [
        {"type": "text", "text": "標題", "x": 80, "y": 200,
         "font_size": 72, "color": "#FFFFFF",
         "delay": 0.5, "duration": 0.8},
        {"type": "number", "value": 47, "suffix": "％", "x": 80, "y": 400,
         "font_size": 160, "color": "#FFD400",
         "delay": 1.0, "duration": 1.2},
        {"type": "bar", "value": 71, "max": 71, "x": 80, "y": 800,
         "width": 920, "height": 36, "color": "#C8FA4A",
         "delay": 1.5, "duration": 1.0}
      ]
    }
  ]
}

注意：
- 百分比一律用全形％。
- ffmpeg rawvideo 一定要餵 rgb24，唔好寫 rgba（曾經出壞片）。
- 字體：盡量用系統 CJK 字體（Noto Sans CJK / PingFang / Microsoft YaHei）；
  搵唔到就用 PIL 預設字體（中文會顯示唔到，要裝字體先）。
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def find_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "C:/Windows/Fonts/msyh.ttc",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_element(base: Image.Image, el: dict, t: float) -> None:
    """Draw one element at time t (seconds) onto base (RGBA overlay)."""
    delay = float(el.get("delay", 0.0))
    dur = float(el.get("duration", 0.8))
    if t < delay:
        return
    p = ease_out_cubic((t - delay) / dur) if dur > 0 else 1.0
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    kind = el.get("type", "text")
    x, y = int(el.get("x", 80)), int(el.get("y", 200))
    # 淡入升起：由下 24px 升上來，透明度跟 p
    rise = int(24 * (1.0 - p))
    alpha = int(255 * p)
    color = el.get("color", "#FFFFFF")
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5)) if color.startswith("#") else (255, 255, 255)

    if kind == "text":
        font = find_font(int(el.get("font_size", 64)))
        d.text((x, y + rise), str(el.get("text", "")), font=font, fill=(r, g, b, alpha))
    elif kind == "number":
        # count-up：0 -> value
        value = float(el.get("value", 0))
        shown = int(round(value * ease_out_cubic((t - delay) / dur))) if dur > 0 else int(value)
        font = find_font(int(el.get("font_size", 120)))
        text = f"{shown}{el.get('suffix', '％')}"
        d.text((x, y + rise), text, font=font, fill=(r, g, b, alpha))
    elif kind == "bar":
        # bar 闊度按 value/max 縮放，唔可以全部一樣長
        max_v = float(el.get("max", 100)) or 100.0
        full_w = int(el.get("width", 920))
        w = int(full_w * float(el.get("value", 0)) / max_v * p)
        h = int(el.get("height", 36))
        d.rectangle([x, y + rise, x + w, y + rise + h], fill=(r, g, b, alpha))
    base.alpha_composite(overlay)


def render_slide(slide: dict, width: int, height: int, fps: int, out_path: Path) -> None:
    duration = float(slide.get("duration", 5.0))
    bg_path = slide.get("background")
    if bg_path and Path(bg_path).exists():
        bg = Image.open(bg_path).convert("RGB").resize((width, height))
    else:
        bg = Image.new("RGB", (width, height), (20, 20, 30))
    n_frames = int(duration * fps)
    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(n_frames):
            t = i / fps
            frame = bg.convert("RGBA")
            for el in slide.get("elements", []):
                draw_element(frame, el, t)
            proc.stdin.write(frame.convert("RGB").tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {out_path}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Render carousel slides to animated segments")
    ap.add_argument("spec", help="spec JSON file")
    ap.add_argument("--out", required=True, help="output directory for segN.mp4")
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    width = int(spec.get("width", 1080))
    height = int(spec.get("height", 1920))
    fps = int(spec.get("fps", 30))
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    for idx, slide in enumerate(spec.get("slides", []), start=1):
        out_path = outdir / f"seg{idx}.mp4"
        print(f"rendering slide {idx}: {out_path} ({slide.get('duration', 5)}s)")
        render_slide(slide, width, height, fps, out_path)
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
