#!/usr/bin/env python3
"""튤립키우기 안드로이드 런처 아이콘 생성기.

원본: tulip-grow-game/app_icon_512.png (512x512)
출력: android-app/app/src/main/res/mipmap-*/ic_launcher.png, ic_launcher_round.png,
      mipmap-*/ic_launcher_foreground.png (적응형 아이콘 전경), mipmap-anydpi-v26/*.xml

사용법:
    python3 tools/make_icons.py            # 아이콘 생성
    python3 tools/make_icons.py --preview  # 미리보기만 (build/icon_preview/)
"""

import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)
SRC = os.path.normpath(os.path.join(APP_DIR, "..", "app_icon_512.png"))
RES = os.path.join(APP_DIR, "app", "src", "main", "res")

DENSITIES = [
    ("mdpi", 1.0),
    ("hdpi", 1.5),
    ("xhdpi", 2.0),
    ("xxhdpi", 3.0),
    ("xxxhdpi", 4.0),
]

LEGACY_DP = 48          # 아이콘 48dp
ADAPTIVE_DP = 108       # 적응형 아이콘 캔버스 108dp
ADAPTIVE_SCALE = 72.0 / 108.0  # 런처 마스크 지름(72dp)/캔버스(108dp) — 아이콘 테두리까지 그대로 보이게
BG_COLOR = (18, 48, 30, 255)  # #12301E — 원본 아이콘 가장자리 짙은 녹색

SS = 4  # 원형 마스크 안티앨리어싱용 슈퍼샘플링 배수


def load_src():
    if not os.path.exists(SRC):
        sys.exit("원본 아이콘이 없습니다: %s" % SRC)
    im = Image.open(SRC)
    return im.convert("RGBA")


def resize(im, size):
    return im.resize((size, size), Image.LANCZOS)


def round_mask(im):
    """원형 마스크를 적용한 RGBA 이미지 (슈퍼샘플링으로 가장자리 부드럽게)."""
    size = im.width
    big = size * SS
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = im.convert("RGBA")
    out.putalpha(mask)
    return out


def adaptive_foreground(src, size):
    """108dp 캔버스 가운데에 원본을 ADAPTIVE_SCALE 비율로 놓은 전경 이미지."""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner = max(1, int(round(size * ADAPTIVE_SCALE)))
    art = resize(src, inner)
    off = (size - inner) // 2
    canvas.alpha_composite(art, (off, off))
    return canvas


def save(im, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, "PNG", optimize=True)
    return path


def build_preview(src):
    """런처처럼 원형으로 잘린 모습을 한 장에 모아 확인용으로 저장."""
    out_dir = os.path.join(APP_DIR, "build", "icon_preview")
    os.makedirs(out_dir, exist_ok=True)
    cell = 240
    rows = []
    # 1) 원형 마스크(레이시) vs 2) 적응형(원형 크롭) vs 3) 정사각 원본
    legacy = round_mask(resize(src, cell))
    bg = Image.new("RGBA", (cell, cell), BG_COLOR)
    fg = adaptive_foreground(src, cell)
    composed = Image.alpha_composite(bg, fg)
    circle = Image.new("L", (cell, cell), 0)
    ImageDraw.Draw(circle).ellipse((0, 0, cell - 1, cell - 1), fill=255)
    adaptive_view = Image.new("RGBA", (cell, cell), (0, 0, 0, 0))
    adaptive_view.paste(composed, (0, 0), circle)

    sheet = Image.new("RGBA", (cell * 3 + 40, cell), (244, 235, 218, 255))
    sheet.alpha_composite(legacy, (0, 0))
    sheet.alpha_composite(adaptive_view, (cell + 20, 0))
    sheet.alpha_composite(resize(src, cell), (cell * 2 + 40, 0))
    p = os.path.join(out_dir, "preview.png")
    sheet.convert("RGB").save(p)
    return p


def main():
    src = load_src()
    if "--preview" in sys.argv:
        print(build_preview(src))
        return

    written = []
    for name, scale in DENSITIES:
        legacy_px = int(round(LEGACY_DP * scale))
        base = resize(src, legacy_px)
        written.append(save(base, os.path.join(RES, "mipmap-%s" % name, "ic_launcher.png")))
        written.append(
            save(round_mask(base), os.path.join(RES, "mipmap-%s" % name, "ic_launcher_round.png"))
        )
        fg_px = int(round(ADAPTIVE_DP * scale))
        written.append(
            save(
                adaptive_foreground(src, fg_px),
                os.path.join(RES, "mipmap-%s" % name, "ic_launcher_foreground.png"),
            )
        )
    for w in written:
        print(w)


if __name__ == "__main__":
    main()
