#!/usr/bin/env python3
"""
assemble.py — 輪播動畫短片合成

將 anim_slides.py 出嘅每段 mp4 concat，加廣東話旁白＋燒入字幕，出 1080x1920 最終 mp4。

用法：
    python3 assemble.py --segments seg1.mp4 seg2.mp4 \\
        --audio hk1.mp3 hk2.mp3 --subs subs.ass --out final.mp4

    python3 assemble.py --segments seg1.mp4 --audio hk1.mp3 --out final.mp4
    （無字幕檔都得；有字幕檔先燒入）

旁白注意：
- 旁白可以用 edge-tts 生成（例如廣東話聲 zh-HK-HiuMaanNeural），
  呢支 script 唔會自己叫 edge-tts，只負責合成你俾嘅 mp3。
  例：edge-tts --voice zh-HK-HiuMaanNeural --text "你好" --write-media hk1.mp3
- 段數要同 segments 段數一致（一段旁白對一段片）；唔一致會出警告，照做（用最短嗰邊）。

字幕注意：
- 百分比一律用全形％。如果字幕檔入面有半形 %，會印警告，唔會自動改——
  要人手改返全形先，因為半形 % 喺 ASS 入面有機會被當變數。
- 字幕檔支援 .ass / .srt（ffmpeg subtitles filter）。

合成用 ffmpeg concat（同編碼直接接）＋混音＋燒字幕；輸出 yuv420p、AAC。
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def check_subtitles(subs: Path) -> None:
    text = subs.read_text(encoding="utf-8", errors="ignore")
    if "%" in text:
        print("WARNING: 字幕檔有半形 %，請改返全形％先再跑（半形 % 喺 ASS 有機會被當變數）", file=sys.stderr)


def build_concat_list(segments, tmpdir: Path) -> Path:
    lst = tmpdir / "concat.txt"
    with lst.open("w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"file '{Path(seg).resolve()}'\n")
    return lst


def main() -> int:
    ap = argparse.ArgumentParser(description="Assemble carousel reel segments + narration + subtitles")
    ap.add_argument("--segments", nargs="+", required=True, help="segment mp4s in order")
    ap.add_argument("--audio", nargs="*", default=[], help="narration mp3s in order (one per segment)")
    ap.add_argument("--subs", help="subtitle file (.ass/.srt) to burn in")
    ap.add_argument("--out", required=True, help="output mp4 (1080x1920)")
    args = ap.parse_args()

    segments = [Path(s) for s in args.segments]
    for s in segments:
        if not s.exists():
            print(f"missing segment: {s}", file=sys.stderr)
            return 1
    audios = [Path(a) for a in args.audio]
    for a in audios:
        if not a.exists():
            print(f"missing audio: {a}", file=sys.stderr)
            return 1
    if len(audios) and len(audios) != len(segments):
        print(f"WARNING: 段數唔一致：{len(segments)} 段片 vs {len(audios)} 段旁白，用最短嗰邊", file=sys.stderr)

    if args.subs:
        check_subtitles(Path(args.subs))

    with tempfile.TemporaryDirectory() as td:
        tmpdir = Path(td)
        concat = build_concat_list(segments, tmpdir)
        # 先 concat 片段（無聲），再加旁白＋字幕，避免 concat 時音軌對唔齊
        video_only = tmpdir / "video_only.mp4"
        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
               "-c", "copy", str(video_only)]
        subprocess.run(cmd, check=True)

        cmd = ["ffmpeg", "-y", "-i", str(video_only)]
        for a in audios:
            cmd += ["-i", str(a)]
        # 影片：燒字幕（有先燒）＋縮放保 1080x1920；音頻：concat 旁白
        vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2"
        if args.subs:
            vf += f",subtitles='{Path(args.subs).resolve()}'"
        cmd += ["-filter:v", vf]
        if audios:
            cmd += ["-filter_complex", f"concat=n={len(audios)}:v=0:a=1[outa]",
                    "-map", "0:v", "-map", "[outa]"]
        else:
            cmd += ["-map", "0:v"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", str(args.out)]
        subprocess.run(cmd, check=True)

    print(f"done: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
