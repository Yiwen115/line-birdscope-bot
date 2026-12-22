# -*- coding: utf-8 -*-
"""觀察數據圖：近14天紀錄折線圖與鳥種數量長條圖，輸出 PNG 供 LINE 圖片訊息"""

import io
import os
from collections import Counter
from datetime import date, timedelta

NAVY = (15, 32, 64)
GRAY = (90, 96, 120)
LINE = (201, 196, 220)
YELLOW = (255, 200, 0)
CORAL = (255, 90, 78)
BG = (255, 255, 255)


def _font(size):
    from PIL import ImageFont

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chart-font.ttf")
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def render_chart(records):
    """records 為觀察紀錄清單，回傳 PNG bytes，沒有紀錄回 None"""
    if not records:
        return None
    from PIL import Image, ImageDraw

    width, height = 1080, 1850
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    title_f, head_f, label_f, small_f = _font(54), _font(38), _font(30), _font(26)

    draw.rectangle([0, 0, width, 150], fill=YELLOW)
    draw.text((60, 42), "BirdScope 羽見未來", font=title_f, fill=NAVY)
    draw.text((60, 185), "觀察數據", font=head_f, fill=NAVY)
    species = Counter(r["species_zh"] for r in records)
    draw.text(
        (60, 240),
        f"總紀錄 {len(records)} 筆，鳥種 {len(species)} 種",
        font=label_f,
        fill=GRAY,
    )

    # 近14天折線圖
    draw.text((60, 320), "近14天紀錄折線", font=head_f, fill=NAVY)
    today = date.today()
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]
    counts = Counter((r.get("datetime") or "")[:10] for r in records)
    values = [counts.get(d.isoformat(), 0) for d in days]
    x0, y0, x1, y1 = 90, 400, 1010, 720
    max_v = max(values + [1])
    ticks = sorted({round(max_v * i / 4) for i in range(5)})
    for tick in ticks:
        gy = y1 - (y1 - y0) * tick / max_v
        draw.line([x0, gy, x1, gy], fill=LINE, width=2)
        draw.text((30, gy - 15), str(tick), font=small_f, fill=GRAY)
    points = []
    for i, v in enumerate(values):
        px = x0 + (x1 - x0) * i / 13
        py = y1 - (y1 - y0) * v / max_v
        points.append((px, py))
    if len(points) > 1:
        draw.line(points, fill=CORAL, width=6)
    for px, py in points:
        draw.ellipse([px - 8, py - 8, px + 8, py + 8], fill=NAVY)
    for i in (0, 6, 13):
        draw.text(
            (points[i][0] - 35, y1 + 18),
            days[i].strftime("%m/%d"),
            font=small_f,
            fill=GRAY,
        )

    # 鳥種數量長條圖
    draw.text((60, 810), "鳥種數量", font=head_f, fill=NAVY)
    top = species.most_common(5)
    max_s = max([n for _, n in top] + [1])
    y = 880
    for name, n in top:
        draw.text((60, y), name[:8], font=label_f, fill=NAVY)
        bar_x0, bar_x1 = 320, 920
        draw.rectangle([bar_x0, y + 2, bar_x1, y + 34], outline=LINE, width=2)
        draw.rectangle(
            [bar_x0, y + 2, bar_x0 + (bar_x1 - bar_x0) * n / max_s, y + 34],
            fill=YELLOW,
        )
        draw.text((940, y), str(n), font=label_f, fill=NAVY)
        y += 72

    # 地點分布圓餅圖
    draw.text((60, 1280), "地點分布", font=head_f, fill=NAVY)
    locations = Counter((r.get("location") or "未填")[:6] for r in records)
    colors = [(255, 200, 0), (255, 90, 78), (15, 32, 64), (120, 200, 170), (150, 140, 220), (90, 96, 120)]
    total = sum(locations.values()) or 1
    start = -90
    pie_box = [90, 1360, 490, 1760]
    legend_y = 1400
    for i, (name, n) in enumerate(locations.most_common(6)):
        sweep = 360 * n / total
        draw.pieslice(pie_box, start, start + sweep, fill=colors[i % len(colors)], outline=BG, width=3)
        start += sweep
        draw.rectangle([560, legend_y, 600, legend_y + 34], fill=colors[i % len(colors)])
        draw.text((620, legend_y), f"{name} {n}筆", font=label_f, fill=NAVY)
        legend_y += 64

    draw.line([60, 1790, 1020, 1790], fill=LINE, width=2)
    draw.text((60, 1805), "依你的 LINE 觀察紀錄統計", font=small_f, fill=GRAY)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_share_card(records):
    """分享紀錄卡：可傳給朋友的觀察成果圖，沒有紀錄回 None"""
    if not records:
        return None
    from PIL import Image, ImageDraw

    width, height = 1080, 1080
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    title_f, head_f, label_f, small_f = _font(54), _font(42), _font(34), _font(28)
    species = Counter(r["species_zh"] for r in records)

    draw.rectangle([0, 0, width, 170], fill=YELLOW)
    draw.text((60, 50), "BirdScope 羽見未來", font=title_f, fill=NAVY)
    draw.text((60, 220), "我的觀察紀錄", font=head_f, fill=NAVY)
    draw.text((60, 300), f"總紀錄 {len(records)} 筆", font=label_f, fill=NAVY)
    draw.text((60, 360), f"鳥種 {len(species)} 種", font=label_f, fill=NAVY)
    top = species.most_common(1)[0]
    draw.text((60, 420), f"常見 {top[0]} {top[1]} 筆", font=label_f, fill=NAVY)

    draw.line([60, 510, 1020, 510], fill=LINE, width=2)
    draw.text((60, 540), "最近紀錄", font=head_f, fill=NAVY)
    y = 620
    for r in records[:3]:
        draw.text((60, y), r["species_zh"][:8], font=label_f, fill=NAVY)
        draw.text((560, y), (r.get("datetime") or "")[:10], font=label_f, fill=GRAY)
        y += 70

    draw.line([60, 880, 1020, 880], fill=LINE, width=2)
    draw.text((60, 920), "一起賞鳥，傳照片辨識查證", font=label_f, fill=NAVY)
    draw.text((60, 985), "LINE @743bwrvf", font=small_f, fill=GRAY)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
