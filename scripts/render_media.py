#!/usr/bin/env python3
"""Render the masq-rs README visuals and product tour video.

Requirements:
    pip install pillow numpy imageio-ffmpeg

Usage:
    python scripts/render_media.py

Outputs:
    docs/assets/hero-banner.png
    docs/assets/architecture.png
    docs/assets/video/masq-rs-intro-poster.png
    docs/assets/video/masq-rs-intro.mp4
    docs/assets/video/masq-rs-intro.gif
    docs/assets/video/dns-demo.gif
"""

from __future__ import annotations

import math
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "assets"
VIDEO_DIR = ASSETS / "video"

W, H, FPS = 1280, 720, 30
DURATION = 27.5

PALETTE = {
    "bg0": (6, 14, 26),
    "bg1": (10, 24, 41),
    "panel": (11, 26, 43),
    "panel_hi": (14, 33, 54),
    "line": (39, 65, 89),
    "line_soft": (30, 52, 74),
    "white": (237, 245, 255),
    "text": (214, 227, 242),
    "muted": (143, 166, 190),
    "faint": (92, 116, 141),
    "mint": (66, 232, 174),
    "cyan": (77, 200, 242),
    "amber": (255, 183, 94),
    "coral": (255, 122, 99),
    "green": (56, 217, 139),
    "terminal": (5, 12, 22),
    "terminal_bar": (12, 25, 42),
}

FONT_CANDIDATES = {
    "display": [
        "C:/Windows/Fonts/bahnschrift.ttf",
        "C:/Windows/Fonts/seguisb.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "bold": [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/seguisb.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "semibold": [
        "C:/Windows/Fonts/seguisb.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
    "body": [
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
    "mono": [
        "C:/Windows/Fonts/CascadiaMono.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ],
    "mono_bold": [
        "C:/Windows/Fonts/CascadiaMono.ttf",
        "C:/Windows/Fonts/consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    ],
}

SCENES = [
    ("brand", 0.0, 3.6),
    ("why", 3.6, 7.6),
    ("demo", 7.6, 15.2),
    ("features", 15.2, 20.4),
    ("architecture", 20.4, 24.5),
    ("cta", 24.5, 27.5),
]


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def ease_out(value: float) -> float:
    value = clamp(value)
    return 1.0 - (1.0 - value) ** 3


def ease_in_out(value: float) -> float:
    value = clamp(value)
    return 0.5 - 0.5 * math.cos(math.pi * value)


def fade(color: tuple[int, int, int, int], factor: float) -> tuple[int, int, int, int]:
    r, g, b, a = color
    return (r, g, b, int(a * clamp(factor)))


def rgba(name: str, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = PALETTE[name]
    return (r, g, b, alpha)


@lru_cache(maxsize=256)
def get_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES[kind]:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default(size=size)


def text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> float:
    return float(draw.textlength(text, font=font))


def draw_text(draw, xy, text, font, fill, anchor="la"):
    draw.text(xy, text, font=font, fill=fill, anchor=anchor)


def draw_centered(draw, center_x, y, text, font, fill):
    draw.text((center_x, y), text, font=font, fill=fill, anchor="ma")


def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if draw.textlength(trial, font=font) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_wrapped(draw, x, y, text, font, fill, max_width, line_gap=1.26):
    lines = wrap_text(draw, text, font, max_width)
    line_height = font.size * line_gap
    for index, line in enumerate(lines):
        draw.text((x, y + index * line_height), line, font=font, fill=fill)
    return y + len(lines) * line_height


def rounded_card(draw, box, radius, fill_color, outline_color=None, width=1, shadow=False):
    x0, y0, x1, y1 = box
    if shadow:
        draw.rounded_rectangle((x0, y0 + 10, x1, y1 + 12), radius=radius, fill=(0, 0, 0, 78))
    draw.rounded_rectangle(box, radius=radius, fill=fill_color, outline=outline_color, width=width)


def draw_logo(draw, x, y, size, alpha=1.0):
    factor = clamp(alpha)
    rounded_card(
        draw,
        (int(x), int(y), int(x + size), int(y + size)),
        max(12, size // 5),
        fill_color=fade(rgba("mint", 24), factor),
        outline_color=fade(rgba("mint", 165), factor),
        width=max(1, size // 36),
    )
    line_color = fade(rgba("mint", 235), factor)
    node_color = fade(rgba("white", 255), factor)
    accent = fade(rgba("cyan", 255), factor)
    p = lambda px, py: (x + px * size, y + py * size)
    left, top, right, mid = p(0.25, 0.68), p(0.50, 0.27), p(0.75, 0.68), p(0.50, 0.57)
    w = max(2, size // 26)
    draw.line([left, top, right], fill=line_color, width=w, joint="curve")
    draw.line([left, mid, right], fill=fade(rgba("mint", 120), factor), width=max(1, w - 1))
    radius = max(3, size // 15)
    for point, color in ((left, node_color), (top, accent), (right, node_color), (mid, line_color)):
        draw.ellipse((point[0] - radius, point[1] - radius, point[0] + radius, point[1] + radius), fill=color)


def draw_wordmark(draw, center_x, y, size, alpha=1.0):
    font = get_font("display", size)
    left, right = "masq", "-rs"
    left_w = text_width(draw, left, font)
    right_w = text_width(draw, right, font)
    x = center_x - (left_w + right_w) / 2
    draw.text((x, y), left, font=font, fill=fade(rgba("white"), alpha), anchor="la")
    draw.text((x + left_w, y), right, font=font, fill=fade(rgba("mint"), alpha), anchor="la")


def draw_wordmark_at(draw, x, y, size):
    font = get_font("display", size)
    left, right = "masq", "-rs"
    draw.text((x, y), left, font=font, fill=rgba("white"), anchor="la")
    draw.text((x + text_width(draw, left, font), y), right, font=font, fill=rgba("mint"), anchor="la")


@lru_cache(maxsize=16)
def make_background(width, height, variant=0):
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = xx / max(1, width - 1)
    ny = yy / max(1, height - 1)
    mix = np.clip(0.38 * nx + 0.62 * ny, 0.0, 1.0)
    top = np.array(PALETTE["bg0"], dtype=np.float32)
    bottom = np.array((12, 30, 50), dtype=np.float32)
    base = top[None, None, :] * (1.0 - mix[..., None]) + bottom[None, None, :] * mix[..., None]

    def add_glow(cx, cy, radius, color, strength):
        distance = np.sqrt(((nx - cx) / radius) ** 2 + ((ny - cy) / (radius * 0.78)) ** 2)
        glow = np.exp(-(distance**2) * 3.4)
        base[...] += np.array(color, dtype=np.float32)[None, None, :] * glow[..., None] * strength

    if variant % 2 == 0:
        add_glow(0.82, 0.18, 0.62, PALETTE["mint"], 0.14)
        add_glow(0.12, 0.88, 0.58, PALETTE["cyan"], 0.10)
    else:
        add_glow(0.16, 0.22, 0.60, PALETTE["cyan"], 0.12)
        add_glow(0.86, 0.84, 0.58, PALETTE["mint"], 0.11)

    vignette = np.clip(1.0 - 0.38 * (((nx - 0.5) ** 2 + (ny - 0.5) ** 2) * 2.6), 0.62, 1.0)
    base *= vignette[..., None]
    image = Image.fromarray(np.uint8(np.clip(base, 0, 255)), mode="RGB").convert("RGBA")
    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    grid_draw = ImageDraw.Draw(grid)
    step = max(36, width // 32)
    for gx in range(0, width, step):
        grid_draw.line((gx, 0, gx, height), fill=(120, 170, 215, 9), width=1)
    for gy in range(0, height, step):
        grid_draw.line((0, gy, width, gy), fill=(120, 170, 215, 9), width=1)
    image.alpha_composite(grid)
    return image


def draw_background_motif(draw, width, height, alpha=1.0, phase=0.0):
    nodes = [
        (0.08, 0.18),
        (0.18, 0.31),
        (0.91, 0.16),
        (0.84, 0.34),
        (0.94, 0.79),
        (0.77, 0.88),
        (0.09, 0.82),
    ]
    links = [(0, 1), (2, 3), (4, 5), (6, 1)]
    for a, b in links:
        p1 = (nodes[a][0] * width, nodes[a][1] * height)
        p2 = (nodes[b][0] * width, nodes[b][1] * height)
        draw.line((p1, p2), fill=fade(rgba("cyan", 50), alpha), width=1)
        travel = (phase + a * 0.17) % 1.0
        px = p1[0] + (p2[0] - p1[0]) * travel
        py = p1[1] + (p2[1] - p1[1]) * travel
        draw.ellipse((px - 2, py - 2, px + 2, py + 2), fill=fade(rgba("mint", 170), alpha))
    for index, (nx, ny) in enumerate(nodes):
        px, py = nx * width, ny * height
        pulse = 1.0 + 0.25 * math.sin(phase * math.tau + index)
        radius = 4 * pulse
        draw.ellipse(
            (px - radius, py - radius, px + radius, py + radius),
            fill=fade(rgba("cyan", 140), alpha),
            outline=fade(rgba("mint", 110), alpha),
            width=1,
        )


def draw_kicker(draw, x, y, text, alpha=1.0, color_name="mint"):
    font = get_font("mono_bold", 15)
    draw_text(draw, (x, y), text.upper(), font, fade(rgba(color_name), alpha))


def draw_chapter_tag(draw, index, title, alpha=1.0):
    font = get_font("mono", 14)
    label = f"{index:02d} / {title.upper()}"
    draw_text(draw, (W - 66, 34), label, font, fade(rgba("muted", 175), alpha), anchor="ra")


def draw_pill(draw, x, y, text, font, color_name, alpha=1.0, filled=False, pad_x=18, pad_y=9):
    width = text_width(draw, text, font)
    height = font.size + pad_y * 2
    box = (int(x), int(y), int(x + width + pad_x * 2), int(y + height))
    fill_color = fade(rgba(color_name, 52 if filled else 20), alpha)
    outline = fade(rgba(color_name, 150), alpha)
    rounded_card(draw, box, height // 2, fill_color=fill_color, outline_color=outline, width=1)
    draw_text(draw, (x + pad_x, y + pad_y - 1), text, font, fade(rgba("white" if filled else color_name, 245), alpha))
    return box[2] - box[0]


def draw_ring(draw, cx, cy, radius, color, width=1):
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=color, width=width)


def draw_progress_bar(image, current_time):
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    y = H - 6
    draw.rectangle((0, y, W, H), fill=(4, 10, 18, 170))
    for _, start, end in SCENES:
        x0 = int((start / DURATION) * W)
        x1 = int((end / DURATION) * W) - 4
        draw.rounded_rectangle((x0 + 2, y, x1, y + 3), radius=2, fill=(57, 86, 113, 120))
        if current_time >= end:
            active_end = x1
        elif current_time >= start:
            active_end = x0 + int((x1 - x0) * clamp((current_time - start) / (end - start)))
        else:
            active_end = x0
        if active_end >= x0 + 4:
            draw.rounded_rectangle((x0 + 2, y, active_end, y + 3), radius=2, fill=rgba("mint", 235))
    image.alpha_composite(overlay)


def draw_brand_scene(draw, local, duration, alpha):
    enter = ease_out(clamp(local / 0.8))
    cy = H * 0.47
    for ring in range(4):
        radius = 150 + ring * 84 + 8 * math.sin(local * 1.3 + ring)
        draw_ring(draw, W / 2, cy, radius, fade(rgba("mint", 42 - ring * 7), alpha * enter), width=1)

    draw_kicker(draw, W / 2 - 165, 142, "OPEN SOURCE  /  RUST  /  DNS + DHCP", alpha * enter)
    logo_size = 98
    draw_logo(draw, W / 2 - logo_size / 2, 186 - (1 - enter) * 16, logo_size, alpha * enter)
    draw_wordmark(draw, W / 2, 322 - (1 - enter) * 12, 112, alpha)
    subtitle = "Memory-safe DNS infrastructure, built for dnsmasq compatibility."
    draw_centered(draw, W / 2, 462, subtitle, get_font("semibold", 28), fade(rgba("text"), alpha))

    pills = ["Compatibility-first", "Rust safety", "Measurable parity"]
    pill_font = get_font("semibold", 18)
    widths = [text_width(draw, item, pill_font) + 36 for item in pills]
    gap = 16
    total = sum(widths) + gap * (len(pills) - 1)
    px = W / 2 - total / 2
    for index, (label, width) in enumerate(zip(pills, widths)):
        reveal = ease_out(clamp((local - 0.45 - index * 0.12) / 0.45))
        if reveal <= 0:
            continue
        y = 525 + (1 - reveal) * 8
        rounded_card(
            draw,
            (int(px), int(y), int(px + width), int(y + 40)),
            20,
            fill_color=fade(rgba("mint", 20), alpha * reveal),
            outline_color=fade(rgba("mint", 120), alpha * reveal),
            width=1,
        )
        draw_text(draw, (px + 18, y + 5), label, pill_font, fade(rgba("white", 225), alpha * reveal))
        px += width + gap

    line_progress = ease_out(clamp((local - 0.15) / 1.1))
    half = 260 * line_progress
    draw.line((W / 2 - half, 610, W / 2 + half, 610), fill=fade(rgba("mint", 170), alpha), width=2)
    draw_text(draw, (W / 2, 632), "github.com/zuoanCo/masq-rs", get_font("mono", 18), fade(rgba("muted"), alpha), anchor="ma")


def draw_why_scene(draw, local, duration, alpha):
    enter = ease_out(clamp(local / 0.65))
    draw_kicker(draw, 82, 58, "THE OPPORTUNITY", alpha * enter)
    draw_text(draw, (80, 86), "Why rewrite dnsmasq?", get_font("display", 50), fade(rgba("white"), alpha * enter))
    draw_text(draw, (82, 147), "The risk boundary is the code parsing untrusted network traffic.", get_font("body", 20), fade(rgba("muted"), alpha * enter))

    left_slide = (1 - ease_out(clamp(local / 0.75))) * -38
    right_slide = (1 - ease_out(clamp((local - 0.12) / 0.75))) * 38

    lx0, ly0, lx1, ly1 = 82 + left_slide, 194, 596 + left_slide, 588
    rounded_card(draw, (int(lx0), int(ly0), int(lx1), int(ly1)), 22, fill_color=fade(rgba("panel"), alpha * 0.94), outline_color=fade((95, 58, 58, 190), alpha), width=1, shadow=True)
    draw_pill(draw, lx0 + 28, ly0 + 26, "C daemon / network edge", get_font("mono_bold", 14), "coral", alpha)
    draw_text(draw, (lx0 + 28, ly0 + 78), "The reality today", get_font("display", 31), fade(rgba("white"), alpha))
    left_points = [
        "Parses untrusted DNS and DHCP packets",
        "Runs unattended for months",
        "Memory-unsafe parser surface",
        "Behavior drift is expensive to measure",
    ]
    for index, point in enumerate(left_points):
        reveal = ease_out(clamp((local - 0.42 - index * 0.14) / 0.35))
        if reveal <= 0:
            continue
        y = ly0 + 142 + index * 55
        draw.ellipse((lx0 + 30, y + 8, lx0 + 38, y + 16), fill=fade(rgba("coral"), alpha * reveal))
        draw_text(draw, (lx0 + 52, y), point, get_font("body", 20), fade(rgba("text", 235), alpha * reveal))

    rx0, ry0, rx1, ry1 = 684 + right_slide, 194, 1198 + right_slide, 588
    rounded_card(draw, (int(rx0), int(ry0), int(rx1), int(ry1)), 22, fill_color=fade(rgba("panel"), alpha * 0.94), outline_color=fade((43, 105, 93, 200), alpha), width=1, shadow=True)
    draw_pill(draw, rx0 + 28, ry0 + 26, "Rust core / compatibility-first", get_font("mono_bold", 14), "mint", alpha)
    draw_text(draw, (rx0 + 28, ry0 + 78), "The masq-rs approach", get_font("display", 31), fade(rgba("white"), alpha))
    right_points = [
        "Safe packet handling by default",
        "Familiar dnsmasq-style config",
        "Differential parity tests",
        "Incremental path to DHCPv4",
    ]
    for index, point in enumerate(right_points):
        reveal = ease_out(clamp((local - 0.52 - index * 0.14) / 0.35))
        if reveal <= 0:
            continue
        y = ry0 + 142 + index * 55
        draw.ellipse((rx0 + 30, y + 8, rx0 + 38, y + 16), fill=fade(rgba("mint"), alpha * reveal))
        draw_text(draw, (rx0 + 52, y), point, get_font("body", 20), fade(rgba("text", 235), alpha * reveal))

    bridge_reveal = ease_out(clamp((local - 0.35) / 0.5))
    bx = W / 2
    draw.line((612, 380, 668, 380), fill=fade(rgba("line"), alpha * bridge_reveal), width=2)
    pulse_x = 612 + ((local * 95) % 56)
    draw.ellipse((pulse_x - 4, 376, pulse_x + 4, 384), fill=fade(rgba("mint"), alpha))
    label = "COMPATIBILITY"
    label_font = get_font("mono_bold", 12)
    label_w = text_width(draw, label, label_font) + 22
    rounded_card(draw, (int(bx - label_w / 2), 362, int(bx + label_w / 2), 398), 18, fill_color=fade(rgba("panel_hi"), alpha), outline_color=fade(rgba("mint", 150), alpha), width=1)
    draw_text(draw, (bx, 369), label, label_font, fade(rgba("mint"), alpha), anchor="ma")

    quote_alpha = alpha * ease_out(clamp((local - 0.9) / 0.6))
    draw_centered(draw, W / 2, 635, "Replace the risk boundary - not the operator's mental model.", get_font("semibold", 22), fade(rgba("text"), quote_alpha))


def draw_terminal_segments(draw, x, y, segments, font):
    cursor = x
    for text, color in segments:
        draw.text((cursor, y), text, font=font, fill=color)
        cursor += text_width(draw, text, font)


def draw_demo_scene(draw, local, duration, alpha):
    enter = ease_out(clamp(local / 0.55))
    draw_kicker(draw, 82, 54, "FEATURE DEMO", alpha * enter)
    draw_text(draw, (80, 80), "From config check to live DNS answers", get_font("display", 43), fade(rgba("white"), alpha * enter))
    draw_text(draw, (82, 136), "real masqd binary  |  local rules demo  |  no external DNS required", get_font("mono", 15), fade(rgba("muted", 210), alpha * enter))

    x0, y0, x1, y1 = 70, 170, 1210, 688
    rounded_card(draw, (x0, y0, x1, y1), 18, fill_color=fade(rgba("terminal", 244), alpha), outline_color=fade(rgba("line"), alpha), width=1, shadow=True)
    rounded_card(draw, (x0 + 1, y0 + 1, x1 - 1, y0 + 44), 17, fill_color=fade(rgba("terminal_bar", 255), alpha), outline_color=fade(rgba("line_soft"), alpha), width=1)
    draw.rectangle((x0 + 2, y0 + 36, x1 - 2, y0 + 46), fill=fade(rgba("terminal_bar", 255), alpha))
    for index, color_name in enumerate(("coral", "amber", "green")):
        cx = x0 + 25 + index * 22
        draw.ellipse((cx - 6, y0 + 17, cx + 6, y0 + 29), fill=fade(rgba(color_name), alpha))
    draw_text(draw, (W / 2, y0 + 12), "masqd  |  examples/masqd.conf", get_font("mono", 15), fade(rgba("muted"), alpha), anchor="ma")

    body_x = 104
    start_y = y0 + 67
    line_h = 43
    mono = get_font("mono", 20)
    cmd_color = rgba("white", 242)
    prompt_color = rgba("mint", 255)
    output_color = rgba("muted", 230)
    accent_color = rgba("cyan", 255)
    green_color = rgba("green", 255)
    dim_color = rgba("faint", 220)

    def typed_command(command, start, end, y):
        progress = clamp((local - start) / (end - start))
        typed = command[: int(len(command) * progress)]
        if typed:
            draw_text(draw, (body_x, y), typed, mono, fade(prompt_color if typed.startswith("$") else cmd_color, alpha))
            if progress < 1.0:
                cursor_x = body_x + text_width(draw, typed, mono) + 2
                draw.rectangle((cursor_x, y + 2, cursor_x + 10, y + 23), fill=fade(rgba("mint"), alpha))

    # 1. masqd check
    typed_command("$ masqd check --config examples/masqd.conf", 0.12, 0.92, start_y)
    if local > 0.98:
        a = alpha * ease_out(clamp((local - 0.98) / 0.25))
        draw_terminal_segments(
            draw, body_x, start_y + line_h,
            [
                ("  listen: ", fade(dim_color, a)),
                ("127.0.0.1:5353", fade(accent_color, a)),
                ("   cache: ", fade(dim_color, a)),
                ("2048", fade(accent_color, a)),
                ("   static rules: ", fade(dim_color, a)),
                ("2", fade(accent_color, a)),
            ],
            mono,
        )
    if local > 1.18:
        a = alpha * ease_out(clamp((local - 1.18) / 0.25))
        draw_terminal_segments(draw, body_x, start_y + line_h * 2, [("  configuration: ", fade(output_color, a)), ("OK", fade(green_color, a))], mono)

    # 2. masqd run
    typed_command("$ masqd run --config examples/masqd.conf", 1.62, 2.32, start_y + line_h * 3)
    if local > 2.38:
        a = alpha * ease_out(clamp((local - 2.38) / 0.25))
        draw_terminal_segments(
            draw, body_x, start_y + line_h * 4,
            [("  INFO ", fade(green_color, a)), (" listening for DNS over UDP and TCP on ", fade(output_color, a)), ("127.0.0.1:5353", fade(accent_color, a))],
            mono,
        )

    # 3. query router.lan
    typed_command("$ dig @127.0.0.1 -p 5353 router.lan A", 2.95, 3.65, start_y + line_h * 5)
    if local > 3.72:
        a = alpha * ease_out(clamp((local - 3.72) / 0.25))
        draw_terminal_segments(draw, body_x, start_y + line_h * 6, [("  router.lan.            120  IN  A  ", fade(output_color, a)), ("192.168.1.1", fade(rgba("mint"), a))], mono)

    # 4. query example.test
    typed_command("$ dig @127.0.0.1 -p 5353 www.example.test A", 4.35, 5.08, start_y + line_h * 7)
    if local > 5.15:
        a = alpha * ease_out(clamp((local - 5.15) / 0.25))
        draw_terminal_segments(draw, body_x, start_y + line_h * 8, [("  www.example.test.       60  IN  A  ", fade(output_color, a)), ("192.0.2.10", fade(rgba("mint"), a))], mono)

    if local > 5.95:
        reveal = ease_out(clamp((local - 5.95) / 0.45))
        bx, by = x1 - 245, y1 - 51
        rounded_card(draw, (bx, by, bx + 215, by + 34), 17, fill_color=fade(rgba("mint", 28), alpha * reveal), outline_color=fade(rgba("mint", 160), alpha * reveal), width=1)
        draw_text(draw, (bx + 17, by + 7), "DNS MVP verified", get_font("mono_bold", 15), fade(rgba("mint"), alpha * reveal))


def draw_feature_icon(draw, kind, x, y, size, color, alpha=1.0):
    col = fade(color, alpha)
    soft = fade((color[0], color[1], color[2], 38), alpha)
    rounded_card(draw, (int(x), int(y), int(x + size), int(y + size)), size // 4, fill_color=soft, outline_color=fade((color[0], color[1], color[2], 110), alpha))
    cx, cy = x + size / 2, y + size / 2
    r = size * 0.25
    w = max(2, size // 18)
    if kind == "target":
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=w)
        draw.ellipse((cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42), fill=col)
    elif kind == "cache":
        draw.rounded_rectangle((cx - r, cy - r, cx + r, cy + r), radius=3, outline=col, width=w)
        draw.line((cx - r, cy, cx + r, cy), fill=col, width=w)
        draw.line((cx - r * 0.35, cy - r * 0.55, cx + r * 0.35, cy - r * 0.55), fill=col, width=w)
    elif kind == "route":
        draw.line((cx - r, cy + r * 0.7, cx, cy - r * 0.7, cx + r, cy + r * 0.7), fill=col, width=w, joint="curve")
        for px, py in ((cx - r, cy + r * 0.7), (cx, cy - r * 0.7), (cx + r, cy + r * 0.7)):
            draw.ellipse((px - 3, py - 3, px + 3, py + 3), fill=col)
    elif kind == "transport":
        draw.line((cx - r, cy - 4, cx + r, cy - 4), fill=col, width=w)
        draw.polygon([(cx + r - 7, cy - 10), (cx + r, cy - 4), (cx + r - 7, cy + 2)], fill=col)
        draw.line((cx + r, cy + 8, cx - r, cy + 8), fill=col, width=w)
        draw.polygon([(cx - r + 7, cy + 2), (cx - r, cy + 8), (cx - r + 7, cy + 14)], fill=col)
    elif kind == "edns":
        draw.rounded_rectangle((cx - r, cy - r * 0.7, cx + r, cy + r * 0.7), radius=5, outline=col, width=w)
        draw.text((cx, cy - 1), "0", font=get_font("mono_bold", 11), fill=col, anchor="mm")
    elif kind == "shield":
        pts = [(cx, cy - r * 1.05), (cx + r * 0.9, cy - r * 0.55), (cx + r * 0.72, cy + r * 0.6), (cx, cy + r), (cx - r * 0.72, cy + r * 0.6), (cx - r * 0.9, cy - r * 0.55)]
        draw.line(pts + [pts[0]], fill=col, width=w)
        draw.line((cx - r * 0.28, cy, cx - r * 0.05, cy + r * 0.26, cx + r * 0.38, cy - r * 0.28), fill=col, width=w, joint="curve")


def draw_features_scene(draw, local, duration, alpha):
    enter = ease_out(clamp(local / 0.55))
    draw_kicker(draw, 80, 48, "PLATFORM CAPABILITIES", alpha * enter)
    draw_text(draw, (78, 74), "Built for real network operations", get_font("display", 45), fade(rgba("white"), alpha * enter))
    draw_text(draw, (1198, 92), "Secure defaults. Explicit behavior.", get_font("body", 18), fade(rgba("muted"), alpha * enter), anchor="ra")

    cards = [
        ("Local authority", "Exact host records and suffix-matched address rules.", "address=  |  host-record=", "target", "mint"),
        ("TTL-aware cache", "Positive answers, SOA negative caching, bounded eviction, safe keys.", "cache-size=2048", "cache", "cyan"),
        ("Domain routing", "Send private suffixes to dedicated upstream resolvers.", "server=/corp/10.0.0.53", "route", "amber"),
        ("UDP + TCP", "Concurrent DNS serving with framed TCP and clean shutdown.", "RFC 1035 framing", "transport", "cyan"),
        ("EDNS-aware", "Echoes EDNS and DO; isolates option-bearing queries from shared cache.", "EDNS(0)", "edns", "mint"),
        ("Operable", "Config checker, explicit warnings, strict CI mode, structured logs.", "masqd check --strict", "shield", "amber"),
    ]
    margin_x, gap_x, gap_y = 64, 24, 22
    card_w = (W - margin_x * 2 - gap_x * 2) // 3
    card_h = 202
    row_y = [166, 390]
    for index, (title, body, tag, icon, color_name) in enumerate(cards):
        reveal = ease_out(clamp((local - 0.18 - index * 0.11) / 0.45))
        if reveal <= 0:
            continue
        col, row = index % 3, index // 3
        x0 = margin_x + col * (card_w + gap_x)
        y0 = row_y[row] + (1 - reveal) * 18
        x1, y1 = x0 + card_w, y0 + card_h
        rounded_card(draw, (x0, y0, x1, y1), 20, fill_color=fade(rgba("panel", 238), alpha * reveal), outline_color=fade(rgba("line_soft"), alpha * reveal), width=1, shadow=True)
        draw_feature_icon(draw, icon, x0 + 22, y0 + 22, 44, rgba(color_name, 240), alpha * reveal)
        draw_text(draw, (x0 + 80, y0 + 23), title, get_font("semibold", 24), fade(rgba("white"), alpha * reveal))
        draw_wrapped(draw, x0 + 23, y0 + 82, body, get_font("body", 17), fade(rgba("text", 225), alpha * reveal), card_w - 46, line_gap=1.25)
        draw_text(draw, (x0 + 23, y1 - 34), tag, get_font("mono", 14), fade(rgba(color_name, 230), alpha * reveal))


def draw_pulse_dot(draw, start, end, progress, color_name, alpha):
    progress = clamp(progress)
    x = start[0] + (end[0] - start[0]) * progress
    y = start[1] + (end[1] - start[1]) * progress
    draw.ellipse((x - 11, y - 11, x + 11, y + 11), fill=fade(rgba(color_name, 25), alpha))
    draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=fade(rgba(color_name, 245), alpha))


def draw_architecture_scene(draw, local, duration, alpha):
    enter = ease_out(clamp(local / 0.55))
    draw_kicker(draw, 80, 46, "ARCHITECTURE", alpha * enter)
    draw_text(draw, (78, 72), "Inside masqd", get_font("display", 45), fade(rgba("white"), alpha * enter))
    draw_text(draw, (1198, 91), "one process. clear boundaries.", get_font("body", 18), fade(rgba("muted"), alpha * enter), anchor="ra")

    rounded_card(draw, (48, 268, 254, 424), 18, fill_color=fade(rgba("panel", 238), alpha), outline_color=fade(rgba("line_soft"), alpha), width=1, shadow=True)
    draw_text(draw, (72, 293), "DNS clients", get_font("semibold", 22), fade(rgba("white"), alpha))
    draw_text(draw, (72, 336), "UDP / TCP", get_font("mono", 17), fade(rgba("cyan"), alpha))
    draw_text(draw, (72, 372), "queries + retries", get_font("body", 15), fade(rgba("muted"), alpha))

    rounded_card(draw, (332, 172, 946, 548), 24, fill_color=fade(rgba("panel", 245), alpha), outline_color=fade((44, 92, 108, 185), alpha), width=1, shadow=True)
    draw_text(draw, (360, 196), "masqd  /  DNS service", get_font("semibold", 24), fade(rgba("white"), alpha))
    draw_text(draw, (916, 202), "Rust core", get_font("mono", 14), fade(rgba("mint"), alpha), anchor="ra")

    modules = [("Local rules", "address=", "mint"), ("TTL cache", "positive + SOA", "cyan"), ("Domain router", "server=/domain/", "amber")]
    for index, (title, subtitle, color_name) in enumerate(modules):
        x0 = 360 + index * 190
        rounded_card(draw, (x0, 258, x0 + 176, 408), 16, fill_color=fade(rgba("panel_hi", 230), alpha), outline_color=fade(rgba(color_name, 105), alpha), width=1)
        draw_text(draw, (x0 + 16, 279), title, get_font("semibold", 19), fade(rgba("white"), alpha))
        draw_text(draw, (x0 + 16, 320), subtitle, get_font("mono", 13), fade(rgba(color_name), alpha))
        draw_pill(draw, x0 + 16, 359, "READY", get_font("mono_bold", 11), color_name, alpha, pad_x=10, pad_y=5)

    rounded_card(draw, (360, 438, 918, 494), 14, fill_color=fade(rgba("mint", 16), alpha), outline_color=fade(rgba("mint", 85), alpha), width=1)
    draw_text(draw, (384, 454), "config loader + validator", get_font("mono", 16), fade(rgba("mint"), alpha))
    draw_text(draw, (886, 455), "warnings / strict mode", get_font("body", 15), fade(rgba("muted"), alpha), anchor="ra")

    rounded_card(draw, (1022, 268, 1232, 424), 18, fill_color=fade(rgba("panel", 238), alpha), outline_color=fade(rgba("line_soft"), alpha), width=1, shadow=True)
    draw_text(draw, (1046, 293), "Upstreams", get_font("semibold", 22), fade(rgba("white"), alpha))
    draw_text(draw, (1046, 336), "UDP / TCP", get_font("mono", 17), fade(rgba("cyan"), alpha))
    draw_text(draw, (1046, 372), "timeout + failover", get_font("body", 15), fade(rgba("muted"), alpha))

    draw.line((254, 346, 332, 346), fill=fade(rgba("line"), alpha), width=2)
    draw.polygon([(332, 346), (322, 340), (322, 352)], fill=fade(rgba("cyan"), alpha))
    draw.line((946, 346, 1022, 346), fill=fade(rgba("line"), alpha), width=2)
    draw.polygon([(1022, 346), (1012, 340), (1012, 352)], fill=fade(rgba("mint"), alpha))
    draw_text(draw, (270, 322), "query", get_font("mono", 12), fade(rgba("faint"), alpha))
    draw_text(draw, (956, 322), "route", get_font("mono", 12), fade(rgba("faint"), alpha))
    draw_pulse_dot(draw, (254, 346), (332, 346), (local * 0.65) % 1.0, "cyan", alpha)
    draw_pulse_dot(draw, (946, 346), (1022, 346), (local * 0.65 + 0.35) % 1.0, "mint", alpha)

    status_cards = [
        (48, 588, 390, 660, "CURRENT", "DNS MVP", "mint"),
        (424, 588, 766, 660, "NEXT", "Differential dnsmasq tests", "amber"),
        (800, 588, 1232, 660, "NEXT", "DHCPv4 + persistent leases", "cyan"),
    ]
    for index, (x0, y0, x1, y1, eyebrow, label, color_name) in enumerate(status_cards):
        reveal = ease_out(clamp((local - 0.55 - index * 0.12) / 0.45))
        if reveal <= 0:
            continue
        rounded_card(draw, (x0, y0, x1, y1), 16, fill_color=fade(rgba("panel", 220), alpha * reveal), outline_color=fade(rgba(color_name, 85), alpha * reveal), width=1)
        draw_text(draw, (x0 + 18, y0 + 12), eyebrow, get_font("mono_bold", 12), fade(rgba(color_name), alpha * reveal))
        draw_text(draw, (x0 + 18, y0 + 34), label, get_font("semibold", 18), fade(rgba("white"), alpha * reveal))


def draw_cta_scene(draw, local, duration, alpha):
    enter = ease_out(clamp(local / 0.7))
    for ring in range(3):
        radius = 170 + ring * 92 + 6 * math.sin(local * 1.5 + ring)
        draw_ring(draw, W / 2, H * 0.48, radius, fade(rgba("mint", 38 - ring * 9), alpha * enter), width=1)
    draw_logo(draw, W / 2 - 47, 112 - (1 - enter) * 14, 94, alpha * enter)
    draw_wordmark(draw, W / 2, 236, 102, alpha)
    draw_centered(draw, W / 2, 372, "Security-conscious DNS infrastructure. Built in the open.", get_font("semibold", 26), fade(rgba("text"), alpha * enter))

    buttons = [("STAR ON GITHUB", "mint", True), ("CONTRIBUTE", "cyan", False), ("TRY THE DNS MVP", "amber", False)]
    button_font = get_font("mono_bold", 16)
    widths = [text_width(draw, label, button_font) + 44 for label, _, _ in buttons]
    total = sum(widths) + 16 * 2
    x = W / 2 - total / 2
    for index, ((label, color_name, filled), width) in enumerate(zip(buttons, widths)):
        reveal = ease_out(clamp((local - 0.4 - index * 0.1) / 0.45))
        if reveal <= 0:
            continue
        y = 438 + (1 - reveal) * 9
        rounded_card(draw, (int(x), int(y), int(x + width), int(y + 42)), 21, fill_color=fade(rgba(color_name, 58 if filled else 18), alpha * reveal), outline_color=fade(rgba(color_name, 170), alpha * reveal), width=1)
        draw_text(draw, (x + 22, y + 11), label, button_font, fade(rgba("white" if filled else color_name), alpha * reveal))
        x += width + 16

    draw_text(draw, (W / 2, 535), "github.com/zuoanCo/masq-rs", get_font("mono_bold", 23), fade(rgba("white"), alpha * enter), anchor="ma")
    draw_text(draw, (W / 2, 588), "MIT OR Apache-2.0  |  Rust 1.85+  |  Early Alpha", get_font("mono", 15), fade(rgba("muted"), alpha * enter), anchor="ma")


SCENE_RENDERERS = {
    "brand": draw_brand_scene,
    "why": draw_why_scene,
    "demo": draw_demo_scene,
    "features": draw_features_scene,
    "architecture": draw_architecture_scene,
    "cta": draw_cta_scene,
}


def render_frame(current_time):
    scene_index = len(SCENES) - 1
    for index, (_, start, end) in enumerate(SCENES):
        if start <= current_time < end:
            scene_index = index
            break
    scene_name, start, end = SCENES[scene_index]
    local = current_time - start
    duration = end - start
    canvas = make_background(W, H, variant=scene_index).copy()
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw_background_motif(draw, W, H, alpha=0.55, phase=(current_time / DURATION) * 2.2)
    fade_in = ease_out(clamp(local / 0.45))
    fade_out = ease_out(clamp((duration - local) / 0.35))
    alpha = min(fade_in, fade_out)
    draw_chapter_tag(draw, scene_index + 1, scene_name, alpha * 0.85)
    SCENE_RENDERERS[scene_name](draw, local, duration, alpha)
    canvas.alpha_composite(overlay)
    draw_progress_bar(canvas, current_time)
    return canvas


def make_hero_banner():
    width, height = 1600, 560
    canvas = make_background(width, height, variant=0).copy()
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw_background_motif(draw, width, height, alpha=0.75, phase=0.18)

    cx, cy = 1295, 268
    for ring in range(4):
        draw_ring(draw, cx, cy, 104 + ring * 44, rgba("mint", 44 - ring * 7), width=1)
    draw_logo(draw, cx - 67, cy - 67, 134, 1.0)
    satellites = [
        (1110, 144, "server=/corp/10.0.0.53", "amber"),
        (1380, 125, "cache hit  |  TTL 60", "cyan"),
        (1405, 392, "UDP + TCP", "mint"),
        (1068, 412, "address=/example/192.0.2.10", "cyan"),
    ]
    for sx, sy, label, color_name in satellites:
        label_font = get_font("mono", 15)
        label_w = text_width(draw, label, label_font) + 28
        draw.line((cx, cy, sx + 10, sy + 16), fill=rgba(color_name, 65), width=1)
        rounded_card(draw, (int(sx), int(sy), int(sx + label_w), int(sy + 34)), 17, fill_color=rgba("panel", 225), outline_color=rgba(color_name, 140), width=1)
        draw_text(draw, (sx + 14, sy + 8), label, label_font, rgba(color_name, 240))

    draw_kicker(draw, 84, 62, "OPEN SOURCE  /  RUST  /  DNS + DHCP", 0.95)
    draw_wordmark_at(draw, 80, 98, 126)
    draw_text(draw, (84, 252), "Memory-safe DNS infrastructure,", get_font("semibold", 31), rgba("white", 235))
    draw_text(draw, (84, 294), "built for dnsmasq compatibility.", get_font("semibold", 31), rgba("white", 235))
    draw_text(draw, (84, 350), "Compatibility-first Rust rewrite with a measurable path from DNS MVP to DHCP.", get_font("body", 20), rgba("muted", 235))

    chips = [("DNS over UDP + TCP", "cyan"), ("TTL-aware cache", "mint"), ("dnsmasq config subset", "amber")]
    x = 84
    for label, color_name in chips:
        used = draw_pill(draw, x, 410, label, get_font("semibold", 17), color_name, 1.0, filled=False, pad_x=16, pad_y=8)
        x += used + 12
    draw_text(draw, (84, 492), "github.com/zuoanCo/masq-rs", get_font("mono_bold", 18), rgba("mint", 235))
    canvas.alpha_composite(overlay)
    ASSETS.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(ASSETS / "hero-banner.png", optimize=True)


def make_poster():
    width, height = 1600, 900
    canvas = make_background(width, height, variant=1).copy()
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw_background_motif(draw, width, height, alpha=0.8, phase=0.35)
    for ring in range(4):
        draw_ring(draw, width / 2, 390, 250 + ring * 78, rgba("mint", 36 - ring * 6), width=1)
    draw_text(draw, (72, 58), "MASQ-RS  /  PRODUCT TOUR", get_font("mono_bold", 18), rgba("mint", 210))
    draw_text(draw, (width - 72, 58), "27.5 SECONDS", get_font("mono", 16), rgba("muted", 190), anchor="ra")
    draw_logo(draw, width / 2 - 55, 112, 110, 1.0)
    draw_wordmark(draw, width / 2, 246, 126, 1.0)
    draw_centered(draw, width / 2, 404, "Memory-safe DNS infrastructure, built for dnsmasq compatibility.", get_font("semibold", 30), rgba("text"))
    px, py, radius = width / 2, 535, 78
    draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill=rgba("mint", 42), outline=rgba("mint", 230), width=3)
    draw.polygon([(px - 21, py - 34), (px - 21, py + 34), (px + 38, py)], fill=rgba("white", 250))
    draw_centered(draw, width / 2, 644, "WATCH THE PRODUCT TOUR", get_font("mono_bold", 20), rgba("white", 235))
    draw_centered(draw, width / 2, 688, "DNS MVP  |  Domain routing  |  Cache  |  Architecture  |  Roadmap", get_font("body", 21), rgba("muted", 230))
    draw_text(draw, (width / 2, 828), "github.com/zuoanCo/masq-rs", get_font("mono_bold", 20), rgba("mint", 235), anchor="ma")
    canvas.alpha_composite(overlay)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(VIDEO_DIR / "masq-rs-intro-poster.png", optimize=True)


def make_architecture_image():
    width, height = 1600, 900
    canvas = make_background(width, height, variant=0).copy()
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw_background_motif(draw, width, height, alpha=0.55, phase=0.1)
    draw_kicker(draw, 76, 50, "ARCHITECTURE", 1.0)
    draw_text(draw, (74, 80), "masq-rs request path", get_font("display", 48), rgba("white"))
    draw_text(draw, (1520, 102), "DNS MVP  |  one process, explicit boundaries", get_font("body", 21), rgba("muted"), anchor="ra")

    rounded_card(draw, (68, 292, 304, 514), 22, fill_color=rgba("panel", 240), outline_color=rgba("line"), width=1, shadow=True)
    draw_text(draw, (98, 322), "DNS clients", get_font("semibold", 27), rgba("white"))
    draw_text(draw, (98, 374), "UDP / TCP", get_font("mono_bold", 21), rgba("cyan"))
    for index, line in enumerate(["stub resolver", "dig / nslookup", "application query"]):
        draw.ellipse((100, 430 + index * 24, 108, 438 + index * 24), fill=rgba("cyan"))
        draw_text(draw, (122, 422 + index * 22), line, get_font("body", 18), rgba("muted"))

    rounded_card(draw, (404, 184, 1196, 656), 28, fill_color=rgba("panel", 246), outline_color=(42, 104, 105, 220), width=2, shadow=True)
    draw_text(draw, (444, 212), "masqd", get_font("display", 34), rgba("white"))
    draw_text(draw, (558, 224), "/  Rust DNS service", get_font("body", 22), rgba("muted"))
    draw_pill(draw, 952, 214, "0 unsafe in project code", get_font("mono_bold", 14), "mint", pad_x=15, pad_y=8)

    modules = [
        (444, "Local rules", "address=  |  host-record=", "Exact hosts + suffix match", "mint"),
        (682, "TTL cache", "positive + SOA negative", "Bounded eviction + safe keys", "cyan"),
        (920, "Domain router", "server=/domain/ip#port", "Longest-suffix selection", "amber"),
    ]
    icon_map = {"Local rules": "target", "TTL cache": "cache", "Domain router": "route"}
    for x0, title, sub, desc, color_name in modules:
        rounded_card(draw, (x0, 306, x0 + 218, 522), 18, fill_color=rgba("panel_hi", 238), outline_color=rgba(color_name, 110), width=1)
        draw_feature_icon(draw, icon_map[title], x0 + 18, 326, 42, rgba(color_name), 1.0)
        draw_text(draw, (x0 + 18, 388), title, get_font("semibold", 23), rgba("white"))
        draw_text(draw, (x0 + 18, 434), sub, get_font("mono", 14), rgba(color_name))
        draw_wrapped(draw, x0 + 18, 466, desc, get_font("body", 16), rgba("muted"), 184, line_gap=1.25)

    rounded_card(draw, (444, 554, 1156, 614), 16, fill_color=rgba("mint", 16), outline_color=rgba("mint", 95), width=1)
    draw_text(draw, (468, 570), "config loader + validator", get_font("mono_bold", 19), rgba("mint"))
    draw_text(draw, (1130, 572), "warnings  |  --strict", get_font("body", 18), rgba("muted"), anchor="ra")

    rounded_card(draw, (1296, 292, 1532, 514), 22, fill_color=rgba("panel", 240), outline_color=rgba("line"), width=1, shadow=True)
    draw_text(draw, (1326, 322), "Upstreams", get_font("semibold", 27), rgba("white"))
    draw_text(draw, (1326, 374), "UDP / TCP", get_font("mono_bold", 21), rgba("mint"))
    for index, line in enumerate(["per-domain servers", "timeout + failover", "round-robin rotation"]):
        draw.ellipse((1328, 430 + index * 24, 1336, 438 + index * 24), fill=rgba("mint"))
        draw_text(draw, (1350, 422 + index * 22), line, get_font("body", 18), rgba("muted"))

    draw.line((304, 402, 404, 402), fill=rgba("line"), width=3)
    draw.polygon([(404, 402), (390, 393), (390, 411)], fill=rgba("cyan"))
    draw_text(draw, (316, 364), "query", get_font("mono", 15), rgba("faint"))
    draw.line((1196, 402, 1296, 402), fill=rgba("line"), width=3)
    draw.polygon([(1296, 402), (1282, 393), (1282, 411)], fill=rgba("mint"))
    draw_text(draw, (1214, 364), "forward", get_font("mono", 15), rgba("faint"))

    footers = [("CLI CHECK", "masqd check --config", "amber"), ("LOGQUERY", "per-query structured logs", "cyan"), ("QUALITY GATE", "CI: fmt + clippy + tests", "mint")]
    for index, (eyebrow, label, color_name) in enumerate(footers):
        x0 = 68 + index * 492
        rounded_card(draw, (x0, 714, x0 + 456, 810), 18, fill_color=rgba("panel", 225), outline_color=rgba(color_name, 90), width=1)
        draw_text(draw, (x0 + 22, 730), eyebrow, get_font("mono_bold", 14), rgba(color_name))
        draw_text(draw, (x0 + 22, 762), label, get_font("semibold", 21), rgba("white"))
    draw_text(draw, (800, 850), "README architecture diagram  |  generated by scripts/render_media.py", get_font("mono", 14), rgba("faint"), anchor="ma")
    canvas.alpha_composite(overlay)
    canvas.convert("RGB").save(ASSETS / "architecture.png", optimize=True)


def build_audio(path):
    sample_rate = 44100
    total_samples = int(sample_rate * DURATION)
    t = np.arange(total_samples, dtype=np.float64) / sample_rate
    stereo = np.zeros((total_samples, 2), dtype=np.float64)
    sections = [
        (0.0, 7.6, [146.83, 220.00, 261.63, 329.63]),
        (7.6, 15.2, [130.81, 196.00, 246.94, 293.66]),
        (15.2, 20.4, [174.61, 261.63, 329.63, 392.00]),
        (20.4, 27.5, [196.00, 293.66, 349.23, 440.00]),
    ]
    for start, end, freqs in sections:
        mask = (t >= max(0.0, start - 0.6)) & (t <= min(DURATION, end + 0.6))
        local_t = t[mask]
        envelope = np.clip((local_t - (start - 0.6)) / 1.4, 0.0, 1.0) * np.clip(((end + 0.6) - local_t) / 1.4, 0.0, 1.0)
        envelope = envelope**1.5
        for channel in range(2):
            detune = 1.0 + (0.0009 if channel == 0 else -0.0009)
            shimmer = 0.82 + 0.18 * np.sin(2.0 * math.pi * 0.08 * local_t + channel * 0.7)
            signal = np.zeros_like(local_t)
            for index, freq in enumerate(freqs):
                phase = index * 0.8 + channel * 0.35
                signal += np.sin(2.0 * math.pi * freq * detune * local_t + phase) * (0.20 / (1.0 + index * 0.15))
                signal += np.sin(2.0 * math.pi * freq * 2.0 * detune * local_t + phase * 0.5) * 0.035
            stereo[mask, channel] += signal * envelope * shimmer

    for scene_time in (0.8, 3.6, 7.6, 15.2, 20.4, 24.5):
        dt = t - scene_time
        mask = dt >= 0
        decay = np.exp(-dt[mask] * 3.3)
        chime = decay * (np.sin(2.0 * math.pi * 659.25 * dt[mask]) * 0.055 + np.sin(2.0 * math.pi * 987.77 * dt[mask]) * 0.03)
        stereo[mask, 0] += chime
        stereo[mask, 1] += chime * 0.96

    fade_in = np.clip(t / 1.2, 0.0, 1.0)
    fade_out = np.clip((DURATION - t) / 1.8, 0.0, 1.0)
    stereo *= (fade_in * fade_out)[:, None]
    peak = np.max(np.abs(stereo))
    if peak > 0:
        stereo = stereo / peak * 0.62
    pcm = np.int16(np.clip(stereo, -1.0, 1.0) * 32767)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())


def render_video():
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    total_frames = int(round(DURATION * FPS))
    with tempfile.TemporaryDirectory(prefix="masq-media-", ignore_cleanup_errors=True) as temp_dir:
        temp_path = Path(temp_dir)
        silent_mp4 = temp_path / "intro-silent.mp4"
        audio_wav = temp_path / "intro-audio.wav"
        output_mp4 = VIDEO_DIR / "masq-rs-intro.mp4"
        command = [
            ffmpeg, "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
            "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent_mp4),
        ]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        assert process.stdin is not None
        for frame_index in range(total_frames):
            frame = render_frame(frame_index / FPS).convert("RGB")
            process.stdin.write(frame.tobytes())
        process.stdin.close()
        stderr = process.stderr.read().decode("utf-8", errors="replace") if process.stderr else ""
        if process.wait() != 0:
            raise RuntimeError(f"ffmpeg failed to render video: {stderr}")
        build_audio(audio_wav)
        subprocess.run(
            [ffmpeg, "-y", "-i", str(silent_mp4), "-i", str(audio_wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(output_mp4)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print(f"wrote {output_mp4.relative_to(ROOT)}")


def make_gif(source, output, start, duration, fps, width, colors):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="masq-gif-") as temp_dir:
        palette = Path(temp_dir) / "palette.png"
        scale = f"scale={width}:-1:flags=lanczos"
        subprocess.run(
            [ffmpeg, "-y", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source), "-vf", f"fps={fps},{scale},palettegen=max_colors={colors}:stats_mode=diff", str(palette)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [ffmpeg, "-y", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", str(source), "-i", str(palette), "-lavfi", f"fps={fps},{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", str(output)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    print(f"wrote {output.relative_to(ROOT)} ({output.stat().st_size / 1024 / 1024:.2f} MB)")


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    make_hero_banner()
    make_poster()
    make_architecture_image()
    render_video()
    intro_mp4 = VIDEO_DIR / "masq-rs-intro.mp4"
    make_gif(intro_mp4, VIDEO_DIR / "dns-demo.gif", start=7.85, duration=7.15, fps=12, width=960, colors=192)
    make_gif(intro_mp4, VIDEO_DIR / "masq-rs-intro.gif", start=0.0, duration=DURATION, fps=8, width=800, colors=128)


if __name__ == "__main__":
    main()





