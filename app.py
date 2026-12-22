# -*- coding: utf-8 -*-
"""BirdScope 羽見未來 LINE 官方帳號後端

照共學小幫手的方法：Render 免費 Web Service + GitHub + Gemini 真 AI
這是獨立專案，不共用共學小幫手的程式、服務與金鑰

功能：歡迎訊息、關鍵字回覆、傳照片 AI 辨識給查證線索、
LINE 上直接記錄觀察（辨識後記錄或手動記錄）、列出紀錄、匯出 CSV 下載
紀錄依 LINE userId 隔離，位置只存使用者主動提供或傳送的，不自動追蹤
儲存是本機檔案，Render 免費服務重啟可能清空，CSV 匯出就是備份方式

環境變數（只寫名稱，真實值由本人親自貼入 Render，不要貼在聊天或文件）：
- LINE_CHANNEL_ACCESS_TOKEN
- LINE_CHANNEL_SECRET
- GEMINI_API_KEY
- GEMINI_MODEL（選填，預設 gemini-2.5-flash）
- PUBLIC_BASE_URL（選填，CSV 下載連結用，Render 會自動提供 RENDER_EXTERNAL_URL）
- PORT（Render 自動提供）

只用 Python 標準函式庫，Render 免費方案不用額外安裝套件
"""

import base64
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import time
import threading
import urllib.request
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import records as store
import charts
import sounds
from config import LINKS
from knowledge import BIRDS, QUESTS, QUIZ, SPOTS, find_bird
from messages import HELP, IDENTIFY_FALLBACK, QUICK_HELP, WELCOME, reply_for_text
from richmenu import richmenu_payload

LINE_REPLY_URL = "https://api.line.me/v2/bot/message/reply"
LINE_CONTENT_URL = "https://api-data.line.me/v2/bot/message/{message_id}/content"
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent"
)

IDENTIFY_PROMPT = """你是 BirdScope 的賞鳥查證助手，請看這張照片，用繁體中文回答
規則：
- 辨識是給線索查證，不是保證正確的答案，不要宣稱百分之百正確
- 照片裡如果不是鳥、太模糊或看不出特徵，要老實說不確定，不要硬猜
- 只根據照片中看得到的羽色、體型、嘴型、頭部與尾部特徵判斷
- 不要宣稱即時鳥況，也不要編造照片裡看不到的資訊
請嚴格照下面三行格式回答，不要加其他文字：
可能鳥種：{中文名}（{學名}）
信心：{高或中或低}
查證線索：{用一到兩句話說明要對照哪些特徵}"""


def env(name):
    return (os.environ.get(name) or "").strip()


def public_base_url():
    return (env("PUBLIC_BASE_URL") or env("RENDER_EXTERNAL_URL")).rstrip("/")


def asset_url(name):
    base = public_base_url()
    return f"{base}/assets/{name}" if base else None


# 使用者傳的鳥照片暫存一小時，讓辨識卡片可以直接顯示原圖
PHOTO_STORE = {}


def save_photo(image_bytes, mime):
    base = public_base_url()
    if not base or not image_bytes:
        return None
    token = secrets.token_hex(16)
    PHOTO_STORE[token] = (image_bytes, mime or "image/jpeg", time.time() + 3600)
    ext = "png" if (mime or "").endswith("png") else "jpg"
    return f"{base}/photo/{token}.{ext}"


def image_message(url):
    return {"type": "image", "originalContentUrl": url, "previewImageUrl": url}


# ---------- LINE 回覆（含快速回覆按鈕） ----------

def qr_message(label, text=None):
    return {
        "type": "action",
        "action": {"type": "message", "label": label, "text": text or label},
    }


def qr_postback(label, data):
    return {
        "type": "action",
        "action": {"type": "postback", "label": label, "data": data, "displayText": label},
    }


def qr_uri(label, uri):
    return {"type": "action", "action": {"type": "uri", "label": label, "uri": uri}}


def qr_location(label="傳送位置"):
    return {"type": "action", "action": {"type": "location", "label": label}}


def qr_camera_roll(label="換角度重拍"):
    return {"type": "action", "action": {"type": "cameraRoll", "label": label}}


def make_reply(text, quick=None):
    """回覆物件：純文字，或文字加快速回覆按鈕"""
    if quick:
        return {"text": text, "quick": quick}
    return text


def to_line_message(reply):
    if isinstance(reply, dict) and reply.get("messages"):
        return reply["messages"][0]
    if isinstance(reply, dict) and reply.get("flex"):
        message = {
            "type": "flex",
            "altText": reply.get("altText", "BirdScope 羽見未來")[:400],
            "contents": reply["flex"],
        }
        if reply.get("quick"):
            message["quickReply"] = {"items": reply["quick"][:13]}
        return message
    if isinstance(reply, dict):
        message = {"type": "text", "text": reply["text"][:4900]}
        if reply.get("quick"):
            message["quickReply"] = {"items": reply["quick"][:13]}
        return message
    return {"type": "text", "text": str(reply)[:4900]}


def _send_line_payload(payload_dict):
    token = env("LINE_CHANNEL_ACCESS_TOKEN")
    payload = json.dumps(payload_dict).encode("utf-8")
    req = urllib.request.Request(
        LINE_REPLY_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status == 200
    except Exception as exc:
        print(f"[error] LINE reply 失敗：{exc}", flush=True)
        return False


def line_reply(reply_token, reply):
    token = env("LINE_CHANNEL_ACCESS_TOKEN")
    if not token:
        text = reply["text"] if isinstance(reply, dict) else str(reply)
        print(f"[local] 未設定 LINE_CHANNEL_ACCESS_TOKEN，略過回覆：{text[:60]}", flush=True)
        return False
    if isinstance(reply, dict) and reply.get("messages"):
        messages = reply["messages"][:5]
    else:
        messages = [to_line_message(reply)]
    ok = _send_line_payload({"replyToken": reply_token, "messages": messages})
    if not ok and isinstance(reply, dict) and reply.get("flex"):
        # Flex 失敗時退回純文字，確保使用者還是收到內容
        print("[warn] Flex 回覆失敗，退回純文字", flush=True)
        fallback = {"text": reply["text"]}
        if reply.get("quick"):
            fallback["quick"] = reply["quick"]
        return _send_line_payload(
            {"replyToken": reply_token, "messages": [to_line_message(fallback)]}
        )
    return ok


def verify_signature(body_bytes, signature):
    """有設定 LINE_CHANNEL_SECRET 時驗證 LINE 簽章，沒有設定就放行並提醒"""
    secret = env("LINE_CHANNEL_SECRET")
    if not secret:
        print("[warn] LINE_CHANNEL_SECRET 未設定，略過簽章驗證", flush=True)
        return True
    if not signature:
        return False
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("utf-8")
    return hmac.compare_digest(expected, signature)


# ---------- 照片辨識 ----------

def download_line_image(message_id):
    token = env("LINE_CHANNEL_ACCESS_TOKEN")
    if not token or not message_id:
        return None, None
    req = urllib.request.Request(
        LINE_CONTENT_URL.format(message_id=message_id),
        headers={"Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            mime = resp.headers.get_content_type() or "image/jpeg"
            return resp.read(), mime
    except Exception as exc:
        print(f"[error] 下載 LINE 圖片失敗：{exc}", flush=True)
        return None, None


def gemini_model():
    """gemini-2.5-flash 已對新使用者停用並回 404，自動改用後繼模型"""
    model = env("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    if model in ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.5-flash-lite"):
        return "gemini-3.5-flash-lite"
    return model


def ask_gemini(image_bytes, mime):
    """呼叫 Gemini 辨識，沒有金鑰或失敗回傳 None，不編造鳥種"""
    api_key = env("GEMINI_API_KEY")
    if not api_key or not image_bytes:
        return None
    model = gemini_model()
    payload = json.dumps(
        {
            "contents": [
                {
                    "parts": [
                        {"text": IDENTIFY_PROMPT},
                        {
                            "inline_data": {
                                "mime_type": (mime or "image/jpeg").replace("image/jpg", "image/jpeg"),
                                "data": base64.b64encode(image_bytes).decode("utf-8"),
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "ignore")[:300]
        print(f"[error] Gemini 呼叫失敗 HTTP {exc.code}：{detail}", flush=True)
        return None
    except Exception as exc:
        print(f"[error] Gemini 呼叫失敗：{exc}", flush=True)
        return None
    try:
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
        return text or None
    except Exception:
        print("[error] Gemini 回傳格式無法解析", flush=True)
        return None


def ask_gemini_text(prompt):
    """呼叫 Gemini 文字問答，沒有金鑰或失敗回傳 None
    後端沒有即時搜尋能力，回答不能宣稱已搜尋多個網站"""
    api_key = env("GEMINI_API_KEY")
    if not api_key:
        return None
    model = gemini_model()
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1600},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip() or None
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "ignore")[:300]
        print(f"[error] Gemini 文字問答失敗 HTTP {exc.code}：{detail}", flush=True)
        return None
    except Exception as exc:
        print(f"[error] Gemini 文字問答失敗：{exc}", flush=True)
        return None


def parse_identification(model_text):
    """解析模型三行格式，回傳 dict 或 None"""
    species = confidence = clues = ""
    for line in (model_text or "").splitlines():
        line = line.strip().lstrip("-* ").replace("**", "")
        label, sep, value = line.partition("：") if "：" in line else line.partition(":")
        if not sep:
            continue
        label, value = label.strip(), value.strip()
        if label in ("可能鳥種", "鳥種", "物種", "名稱", "辨識結果"):
            species = value
        elif label in ("信心", "信心程度", "可信度"):
            confidence = value
        elif label in ("查證線索", "線索", "特徵", "辨識特徵"):
            clues = value
    if not species:
        return None
    match = re.match(r"(.+?)[（(](.+?)[）)]\s*$", species)
    if match:
        species_zh, scientific = match.group(1).strip(), match.group(2).strip()
    else:
        species_zh, scientific = species, ""
    return {
        "species_zh": species_zh,
        "scientific": scientific,
        "confidence": confidence,
        "clues": clues,
        "source": "LINE照片辨識",
    }


def format_identify_reply(model_text):
    parsed = parse_identification(model_text)
    if not parsed:
        return IDENTIFY_FALLBACK
    species = parsed["species_zh"]
    if parsed["scientific"]:
        species += f"（{parsed['scientific']}）"
    lines = [f"可能鳥種：{species}"]
    if parsed["clues"]:
        lines.append(f"查證線索：{parsed['clues']}")
    lines.append(f"對照圖鑑：{LINKS['guide']}")
    if parsed["confidence"].startswith("低") or "不確定" in species:
        lines.append("這張不太確定，建議重拍清楚一點，或點圖鑑自己對照")
    lines.append("辨識是線索不是答案，不確定時換個角度重拍，我再幫你看一次")
    return "\n".join(lines)


def user_id_of(event):
    source = event.get("source") or {}
    return (
        source.get("groupId")
        or source.get("roomId")
        or source.get("userId")
        or "unknown"
    )


def is_group(event):
    return (event.get("source") or {}).get("type") in ("group", "room")


def mentioned_self(event):
    mention = (event.get("message") or {}).get("mention") or {}
    if any(m.get("isSelf") for m in mention.get("mentionees", [])):
        return True
    return "@BirdScope" in ((event.get("message") or {}).get("text") or "")


def handle_image_event(event):
    message_id = (event.get("message") or {}).get("id", "")
    image_bytes, mime = download_line_image(message_id)
    if not image_bytes:
        return IDENTIFY_FALLBACK
    model_text = ask_gemini(image_bytes, mime)
    if not model_text:
        return IDENTIFY_FALLBACK
    parsed = parse_identification(model_text)
    if not parsed:
        return IDENTIFY_FALLBACK
    store.save_last_identification(user_id_of(event), parsed)
    fallback = (
        format_identify_reply(model_text)
        + "\n\n要把這筆存成觀察紀錄嗎，之後可以匯出 CSV"
    )
    species = parsed["species_zh"]
    if parsed["scientific"]:
        species += f"（{parsed['scientific']}）"
    note = "辨識是查證線索不是保證答案"
    if parsed["confidence"].startswith("低"):
        note += "，這張不太確定，建議重拍清楚一點或點圖鑑對照"
    return flex_reply(
        f"辨識結果 {parsed['species_zh']}",
        flex_card(
            species,
            "AI 照片辨識結果",
            [
                ("查證線索", parsed["clues"]),
                ("信心", parsed["confidence"] or "未標示"),
            ],
            buttons=[
                btn_postback("記錄這筆", "action=record_start"),
                btn_uri("對照圖鑑", LINKS["guide"]),
                btn_message("換角度重拍"),
            ],
            note=note,
            image_url=save_photo(image_bytes, mime),
        ),
        fallback,
        quick=[
            qr_postback("記錄這筆", "action=record_start"),
            qr_message("這隻吃什麼"),
            qr_message("在哪看得到"),
            qr_message("怎麼跟相似鳥分辨"),
            qr_message("聽鳥鳴", f"鳥鳴 {parsed['species_zh']}"),
            qr_camera_roll("換角度重拍"),
        ],
    )


# ---------- 觀察紀錄與 CSV 匯出 ----------

def ask_location_reply(draft):
    name = draft.get("species_zh", "這筆")
    return make_reply(
        f"好，記錄「{name}」\n"
        "這隻鳥是在哪裡看到的，可以直接打字（例如淡江宮燈大道），"
        "或傳 LINE 位置給我，不想填就點跳過",
        quick=[
            qr_location("傳送位置"),
            qr_postback("跳過地點", "action=skip_location"),
            qr_postback("取消記錄", "action=cancel_record"),
        ],
    )


def ask_note_reply():
    return make_reply(
        "要加備註嗎，例如數量、行為或天氣，不想填就點跳過",
        quick=[
            qr_postback("跳過備註", "action=skip_note"),
            qr_postback("取消記錄", "action=cancel_record"),
        ],
    )


def saved_reply(record):
    lines = [
        "記錄好了",
        f"鳥種：{record['species_zh']}"
        + (f"（{record['scientific']}）" if record["scientific"] else ""),
        f"時間：{record['datetime']}",
    ]
    if record["location"]:
        lines.append(f"地點：{record['location']}")
    if record["note"]:
        lines.append(f"備註：{record['note']}")
    lines.append("打「我的紀錄」看最近紀錄，打「匯出CSV」下載備份")
    return make_reply(
        "\n".join(lines),
        quick=[
            qr_message("匯出CSV"),
            qr_message("我的紀錄"),
            qr_message("拍照辨識"),
        ],
    )


def start_record(user_id, draft):
    store.set_pending(user_id, {"stage": "location", "draft": draft})
    return ask_location_reply(draft)


def finish_record(user_id, pending):
    record = store.add_record(user_id, pending["draft"])
    return saved_reply(record)


def handle_pending_text(user_id, pending, text):
    draft = pending["draft"]
    if pending["stage"] == "location":
        if text not in ("跳過", "跳過地點"):
            draft["location"] = text
        store.set_pending(user_id, {"stage": "note", "draft": draft})
        return ask_note_reply()
    if pending["stage"] == "note":
        if text not in ("跳過", "跳過備註"):
            draft["note"] = text
        return finish_record(user_id, {"draft": draft})
    store.set_pending(user_id, None)
    return None


def handle_location_message(event):
    user_id = user_id_of(event)
    pending = store.get_pending(user_id)
    if not pending or pending.get("stage") != "location":
        return make_reply(
            "已收到你主動傳送的位置\n"
            "目前沒有正在記錄的鳥，你可以傳鳥照片辨識後記錄，"
            "或打「記錄 白頭翁」手動建一筆，記錄時再傳位置給我\n"
            "淡江三個觀察點是蛋捲廣場、宮燈大道與金雞母周邊，"
            f"網站地圖：{LINKS['map']}",
            quick=[
                qr_message("拍照辨識"),
                qr_message("觀察點"),
                qr_message("我的紀錄"),
            ],
        )
    message = event.get("message") or {}
    draft = pending["draft"]
    draft["location"] = message.get("address") or message.get("title") or "LINE位置"
    draft["latitude"] = message.get("latitude", "")
    draft["longitude"] = message.get("longitude", "")
    store.set_pending(user_id, {"stage": "note", "draft": draft})
    return ask_note_reply()


def my_records_reply(user_id):
    records = store.list_records(user_id, limit=5)
    total = len(store.list_records(user_id))
    if not records:
        return make_reply(
            "你還沒有觀察紀錄\n"
            "傳一張鳥照片辨識後點「記錄這筆」，或打「記錄 白頭翁」手動建一筆",
            quick=[qr_message("拍照辨識"), qr_uri("查圖鑑", LINKS["guide"])],
        )
    lines = [f"你的觀察紀錄（共 {total} 筆，最近 {len(records)} 筆）"]
    for i, r in enumerate(records, 1):
        line = f"{i}. {r['datetime'][:16]} {r['species_zh']}"
        if r["location"]:
            line += f"，{r['location']}"
        lines.append(line)
    lines.append(f"網站觀察紀錄：{LINKS['record']}")
    lines.append("要備份的話點匯出 CSV，下載連結 24 小時內有效")
    rows = []
    for r in records:
        value = r["datetime"][:16]
        if r["location"]:
            value += f"，{r['location']}"
        rows.append((r["species_zh"], value))
    return flex_reply(
        "我的觀察紀錄",
        flex_card(
            "我的紀錄",
            f"共 {total} 筆，最近 {len(records)} 筆",
            rows,
            buttons=[
                btn_message("匯出CSV"),
                btn_message("生態分析", "分析"),
                btn_uri("網站紀錄", LINKS["record"]),
            ],
            note="CSV 下載連結 24 小時內有效",
            image_url=asset_url("banner.png"),
        ),
        "\n".join(lines),
        quick=[
            qr_message("匯出CSV"),
            qr_uri("網站紀錄", LINKS["record"]),
            qr_message("拍照辨識"),
        ],
    )


def export_csv_reply(user_id):
    token, count = store.create_export(user_id)
    if not token:
        return "你還沒有紀錄可以匯出，先傳照片辨識並記錄一筆，或打「記錄 白頭翁」"
    base = public_base_url()
    if not base:
        return (
            "CSV 已產生，但下載連結還沒設定好（缺少 PUBLIC_BASE_URL）\n"
            "部署到 Render 後會自動有連結，你的紀錄都還在"
        )
    return (
        f"CSV 匯出好了，共 {count} 筆\n"
        f"下載：{base}/export/{token}.csv\n"
        "連結 24 小時後到期，建議下載下來備份，Excel 開啟中文不會亂碼"
    )


MANUAL_RECORD_RE = re.compile(r"^(?:手動記錄|記錄|紀錄一筆)[\s:：]+(.+)$")


# ---------- Flex Message 卡片（正式官方帳號呈現，失敗退回純文字） ----------

FLEX_GREEN = "#0F2040"  # 網站深海軍藍
FLEX_AMBER = "#FF5A4E"  # 網站珊瑚紅
FLEX_BLACK = "#0F2040"
FLEX_GRAY = "#5A6078"


def flex_card(title, subtitle, rows, buttons=None, note=None, image_url=None):
    """白底黑字、細線分隔的編輯式卡片，與網站視覺一致"""
    body = [
        {
            "type": "text",
            "text": "BIRDSCOPE 羽見未來",
            "size": "xs",
            "color": FLEX_GREEN,
            "weight": "bold",
        },
        {
            "type": "text",
            "text": title,
            "size": "xl",
            "weight": "bold",
            "color": FLEX_BLACK,
            "wrap": True,
            "margin": "sm",
        },
    ]
    if subtitle:
        body.append(
            {
                "type": "text",
                "text": subtitle,
                "size": "sm",
                "color": FLEX_GRAY,
                "wrap": True,
                "margin": "xs",
            }
        )
    body.append({"type": "separator", "margin": "lg", "color": "#C9C4DC"})
    for label, value in rows:
        if not value:
            continue
        body.append(
            {
                "type": "box",
                "layout": "baseline",
                "spacing": "md",
                "margin": "md",
                "contents": [
                    {
                        "type": "text",
                        "text": label,
                        "size": "sm",
                        "color": FLEX_GREEN,
                        "weight": "bold",
                        "flex": 2,
                    },
                    {
                        "type": "text",
                        "text": str(value),
                        "size": "sm",
                        "color": FLEX_BLACK,
                        "wrap": True,
                        "flex": 5,
                    },
                ],
            }
        )
    if note:
        body.append({"type": "separator", "margin": "lg", "color": "#C9C4DC"})
        body.append(
            {
                "type": "text",
                "text": note,
                "size": "xs",
                "color": FLEX_GRAY,
                "wrap": True,
                "margin": "md",
            }
        )
    bubble = {"type": "bubble", "body": {"type": "box", "layout": "vertical", "contents": body}}
    if image_url:
        bubble["hero"] = {
            "type": "image",
            "url": image_url,
            "size": "full",
            "aspectRatio": "20:13",
            "aspectMode": "cover",
        }
    if buttons:
        bubble["footer"] = {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {
                    "type": "button",
                    "style": "link",
                    "height": "sm",
                    "color": FLEX_GREEN,
                    "action": action,
                }
                for action in buttons
            ],
        }
    return bubble


def flex_reply(alt_text, bubble, fallback_text, quick=None):
    reply = {"flex": bubble, "altText": alt_text[:400], "text": fallback_text}
    if quick:
        reply["quick"] = quick
    return reply


def btn_uri(label, uri):
    return {"type": "uri", "label": label, "uri": uri}


def btn_message(label, text=None):
    return {"type": "message", "label": label, "text": text or label}


def btn_postback(label, data):
    return {"type": "postback", "label": label, "data": data, "displayText": label}


# ---------- 網站功能對應：圖鑑、問答、地圖、鳥鳴、知識卡、任務、闖關、分析、QR ----------

def bird_card_reply(bird, heading):
    rows = [
        ("學名", bird["scientific"]),
        ("外觀", bird["appearance"]),
        ("食性", bird["diet"]),
        ("棲地", bird["habitat"]),
        ("鳴聲", bird["sound"]),
        ("查證提示", bird["tip"]),
    ]
    fallback = heading + f"\n{bird['zh']}（{bird['scientific']}）\n" + "\n".join(
        f"{k}：{v}" for k, v in rows[1:]
    ) + f"\n對照圖鑑：{LINKS['guide']}"
    return flex_reply(
        f"{heading} {bird['zh']}",
        flex_card(
            bird["zh"],
            heading,
            rows,
            buttons=[
                btn_uri("開啟網站圖鑑", LINKS["guide"]),
                btn_message("記錄這隻", f"記錄 {bird['zh']}"),
                btn_message("聽鳥鳴", f"鳥鳴 {bird['zh']}"),
            ],
            note="圖鑑共 824 種，含 32 種台灣特有種",
            image_url=asset_url("banner.png"),
        ),
        fallback,
        quick=[qr_message("每日一鳥"), qr_message("尋寶任務"), qr_message("我的紀錄")],
    )


def guide_search_reply(name):
    if not name:
        return make_reply(
            "請輸入「圖鑑 鳥名」，例如圖鑑 白頭翁\n"
            f"網站圖鑑（824 種）：{LINKS['guide']}",
            quick=[qr_message("圖鑑 白頭翁"), qr_message("每日一鳥"), qr_uri("開啟圖鑑", LINKS["guide"])],
        )
    bird = find_bird(name)
    if bird:
        return bird_card_reply(bird, "鳥類圖鑑")
    answer = ask_gemini_text(
        f"請用繁體中文簡介鳥種「{name}」的基本資料與辨識特徵，包含外觀、食性、棲地、鳴聲"
        "不要編造保育等級、族群數量等精確資料，不確定的地方要明說不確定"
        "如果這不是鳥種名稱或你不確定，請直接說明不確定，不要硬編"
    )
    if answer:
        return make_reply(
            f"圖鑑查詢：{name}\n{clean_plain_text(answer)}\n\n"
            "以上是 AI 整理，建議點網站圖鑑對照照片查證\n"
            f"網站圖鑑：{LINKS['guide']}",
            quick=[qr_uri("開啟圖鑑", LINKS["guide"]), qr_message("每日一鳥")],
        )
    return make_reply(
        f"內建資料裡還沒有「{name}」，我先不編造資料\n"
        f"請到網站圖鑑搜尋對照，共有 824 種：{LINKS['guide']}\n"
        "也可以傳照片給我辨識，我會給查證線索",
        quick=[qr_uri("開啟圖鑑", LINKS["guide"]), qr_message("拍照辨識")],
    )



def clean_plain_text(text):
    """LINE 不渲染 markdown，移除 **、###、條列符號與分隔線，只留乾淨純文字"""
    lines = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if set(line) <= set("-=*_ ") and line:
            continue
        line = line.lstrip("#").strip()
        line = re.sub(r"^[-*+]\s+", "", line)
        line = line.replace("**", "").replace("__", "").replace("`", "")
        lines.append(line)
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def qa_reply(user_id, question):
    context = ""
    last = store.get_last_identification(user_id)
    if last and last.get("species_zh"):
        context = (
            f"使用者剛才傳照片辨識，結果是{last['species_zh']}"
            f"（{last.get('scientific_name', '')}），"
            f"查證線索：{last.get('clues', '')}，信心：{last.get('confidence', '')}\n"
            "問題若提到圖中、這隻、剛才，指的是這次辨識結果\n"
        )
    prompt = (
        "你是 BirdScope 羽見未來的嚴謹查證助手，用繁體中文回答鳥類與生態問題\n"
        "回答精簡清楚，依序寫結論、依據、不確定處、建議查證來源，全文不超過350字"
        "（例如台灣生物多樣性網絡 TBN、eBird、網站圖鑑），每段一到兩句\n"
        "這是LINE純文字，不要用markdown符號，不要星號、井號、條列符號或分隔線\n"
        "後端沒有即時搜尋能力，不要宣稱已搜尋網站或即時鳥況\n"
        "不確定的資料要明說，不要編造精確數字或保育等級\n"
        + context
        + f"問題：{question}"
    )
    answer = ask_gemini_text(prompt) or ask_gemini_text(prompt)
    if not answer:
        return make_reply(
            "AI 問答目前暫時無法回應，我先不編造答案\n"
            "可以打「圖鑑 鳥名」查基本資料，或到網站圖鑑查證：" + LINKS["guide"],
            quick=[qr_message("圖鑑 白頭翁"), qr_message("每日一鳥"), qr_message("使用說明")],
        )
    return make_reply(
        clean_plain_text(answer),
        quick=[qr_message("每日一鳥"), qr_message("尋寶任務"), qr_message("使用說明")],
    )


def map_reply():
    lines = ["觀察地圖與淡江三個觀察點"]
    for name, desc in SPOTS:
        lines.append(f"{name}：{desc}")
    lines.append(f"網站地圖：{LINKS['map']}")
    lines.append("這裡不提供即時鳥況，到現場看到鳥可以傳照片辨識並記錄")
    return make_reply(
        "\n".join(lines),
        quick=[
            qr_uri("開啟網站地圖", LINKS["map"]),
            qr_message("拍照辨識"),
            qr_message("尋寶任務"),
        ],
    )


def sound_reply(name):
    examples = "、".join(sounds.SOUNDS[c]["zh"] for c in sounds.SOUNDS)
    quick = [qr_message("鳥鳴 白頭翁"), qr_message("每日一鳥")]
    if not name:
        return make_reply(
            "打「鳥鳴 鳥名」直接在 LINE 聽鳥聲\n"
            f"目前可聽：{examples}",
            quick=quick,
        )
    bird = find_bird(name)
    if not bird:
        return make_reply(
            f"「{name}」還沒有內建鳥聲\n"
            f"可先聽：{examples}\n"
            f"更多鳥鳴在網站：{LINKS['sound']}",
            quick=quick,
        )
    code = sounds.CODE_BY_ZH.get(bird["zh"])
    base = public_base_url()
    if code and base:
        path, duration = sounds.ensure_sound(code)
        if path and duration:
            info = sounds.SOUNDS[code]
            text = (
                f"{bird['zh']}｜{bird['sound']}\n"
                f"錄音：{info['recordist']}，{info['license']}，Wikimedia Commons\n"
                f"來源：{info['page_url']}"
            )
            audio = {
                "type": "audio",
                "originalContentUrl": f"{base}/sound/{code}.m4a",
                "duration": duration,
                "quickReply": {"items": [
                    qr_message("圖鑑 " + bird["zh"], "圖鑑 " + bird["zh"]),
                    qr_message("每日一鳥"),
                ]},
            }
            return {"text": text, "messages": [{"type": "text", "text": text}, audio]}
    # 查不到錄音、轉檔失敗或沒有公開網址：誠實退回文字加網站連結
    reason = "目前還沒有可直接播放的錄音" if not code else "鳥聲暫時載入失敗"
    return make_reply(
        f"{bird['zh']}｜{bird['sound']}\n"
        f"{reason}，可到網站鳥鳴聆聽：{LINKS['sound']}",
        quick=[qr_uri("開啟鳥鳴", LINKS["sound"]), qr_message("鳥鳴 白頭翁"), qr_message("每日一鳥")],
    )




def share_card_reply(user_id):
    records = store.list_records(user_id)
    if not records:
        return make_reply(
            "還沒有紀錄可以做分享卡，先傳照片辨識並記錄一筆",
            quick=[qr_message("拍照辨識"), qr_message("每日一鳥")],
        )
    try:
        png = charts.render_share_card(records)
        url = save_photo(png, "image/png") if png else None
    except Exception as exc:
        print(f"[error] 分享卡產生失敗：{exc}", flush=True)
        url = None
    if not url:
        return "分享卡暫時產生失敗，稍後再試一次"
    text = "你的觀察紀錄分享卡，長按圖片可以傳給朋友"
    return {"text": text, "messages": [
        image_message(url),
        {"type": "text", "text": text,
         "quickReply": {"items": [qr_message("分析"), qr_message("匯出CSV")]}},
    ]}


def daily_bird_reply():
    """每日一鳥：依日期固定選一種，當天大家看到同一隻，附知識卡與鳥聲"""
    from datetime import date

    bird = BIRDS[date.today().toordinal() % len(BIRDS)]
    card = bird_card_reply(bird, "每日一鳥")
    messages = [to_line_message(card)]
    sound = sound_reply(bird["zh"])
    if isinstance(sound, dict) and sound.get("messages"):
        messages.extend(sound["messages"])
    else:
        messages.append({"type": "text", "text": reply_text_of(sound)})
    return {"text": card["text"], "messages": messages[:5]}


def reply_text_of(reply):
    return reply["text"] if isinstance(reply, dict) else str(reply)


def knowledge_card_reply(name):
    if name:
        bird = find_bird(name)
        if not bird:
            names = "、".join(b["zh"] for b in BIRDS)
            return make_reply(
                f"每日一鳥目前內建台灣常見鳥種，還沒有「{name}」\n"
                f"可以選：{names}\n"
                f"其他鳥種請打「圖鑑 {name}」查詢",
                quick=[qr_message("每日一鳥"), qr_message(f"圖鑑 {name}")],
            )
    else:
        return daily_bird_reply()
    return bird_card_reply(bird, "每日一鳥")


def quest_reply(user_id):
    done = set(store.get_state("quest_progress", user_id, []))
    rows = []
    lines = [f"尋寶任務（已完成 {len(done)}/{len(QUESTS)}）"]
    for qid, title, desc in QUESTS:
        mark = "已完成" if qid in done else "未完成"
        rows.append((f"任務 {qid}", f"{title}（{mark}）\n{desc}"))
        lines.append(f"{qid}. {title}（{mark}）：{desc}")
    lines.append("完成後打「完成任務 編號」，例如完成任務 1")
    lines.append(f"網站任務：{LINKS['quest']}")
    buttons = [btn_uri("開啟網站任務", LINKS["quest"])]
    for qid, _title, _desc in QUESTS:
        if qid not in done:
            buttons.append(btn_message(f"完成任務 {qid}"))
            break
    return flex_reply(
        "尋寶任務",
        flex_card(
            "尋寶任務",
            f"已完成 {len(done)}/{len(QUESTS)}，家人朋友可以一起挑戰",
            rows,
            buttons=buttons,
            note="完成後打「完成任務 編號」記錄進度",
            image_url=asset_url("banner.png"),
        ),
        "\n".join(lines),
        quick=[qr_message("知識闖關"), qr_message("我的紀錄"), qr_message("拍照辨識")],
    )


def complete_quest_reply(user_id, qid_text):
    try:
        qid = int(qid_text)
    except (TypeError, ValueError):
        qid = None
    quest = next((q for q in QUESTS if q[0] == qid), None)
    if not quest:
        return "任務編號不正確，請打「任務」看清單，再打「完成任務 編號」"
    done = list(store.get_state("quest_progress", user_id, []))
    if qid in done:
        return make_reply(
            f"任務 {qid}「{quest[1]}」之前已經完成了，目前進度 {len(done)}/{len(QUESTS)}",
            quick=[qr_message("尋寶任務"), qr_message("知識闖關")],
        )
    done.append(qid)
    store.set_state("quest_progress", user_id, done)
    extra = "\n全部任務完成了，做得很好" if len(done) == len(QUESTS) else ""
    return make_reply(
        f"任務完成：{quest[1]}\n目前進度 {len(done)}/{len(QUESTS)}{extra}",
        quick=[qr_message("尋寶任務"), qr_message("匯出CSV"), qr_message("我的紀錄")],
    )


def quiz_question_reply(state):
    idx = state["index"]
    q = QUIZ[idx]
    options = "\n".join(f"{i + 1}. {opt}" for i, opt in enumerate(q["options"]))
    return make_reply(
        f"知識闖關 第 {idx + 1}/{len(QUIZ)} 題\n{q['question']}\n{options}\n"
        "請點選項或回覆編號，打「退出闖關」可以結束",
        quick=[qr_message(str(i + 1)) for i in range(len(q["options"]))],
    )


def start_quiz_reply(user_id):
    state = {"index": 0, "score": 0}
    store.set_state("quiz", user_id, state)
    return quiz_question_reply(state)


def answer_quiz_reply(user_id, state, text):
    mapping = {"1": 0, "2": 1, "3": 2, "a": 0, "b": 1, "c": 2,
               "A": 0, "B": 1, "C": 2}
    if text not in mapping:
        return None
    q = QUIZ[state["index"]]
    correct = mapping[text] == q["answer"]
    if correct:
        state["score"] += 1
    result = "答對了" if correct else f"這題答案是 {q['answer'] + 1}. {q['options'][q['answer']]}"
    feedback = f"{result}\n解析：{q['explain']}"
    state["index"] += 1
    if state["index"] >= len(QUIZ):
        score = state["score"]
        store.set_state("quiz", user_id, None)
        return make_reply(
            f"{feedback}\n\n闖關完成，你答對 {score}/{len(QUIZ)} 題\n"
            "想再玩一次打「闖關」，也可以去完成尋寶任務",
            quick=[qr_message("闖關"), qr_message("尋寶任務"), qr_message("每日一鳥")],
        )
    store.set_state("quiz", user_id, state)
    nxt = quiz_question_reply(state)
    nxt["text"] = feedback + "\n\n" + nxt["text"]
    return nxt


def analysis_reply(user_id):
    records = store.list_records(user_id)
    if not records:
        return make_reply(
            "生態資料分析\n你還沒有觀察紀錄，先傳照片辨識並記錄一筆，"
            "或打「記錄 白頭翁」手動建一筆，我再幫你統計",
            quick=[qr_message("拍照辨識"), qr_message("尋寶任務")],
        )
    species = Counter(r["species_zh"] for r in records if r["species_zh"])
    locations = Counter(r["location"] or "未填地點" for r in records)
    top_species = "、".join(f"{name} {n} 筆" for name, n in species.most_common(3))
    top_locations = "、".join(f"{name} {n} 筆" for name, n in locations.most_common(3))
    dates = sorted(r["datetime"] for r in records if r["datetime"])
    rows = [
        ("總筆數", f"{len(records)} 筆"),
        ("鳥種數", f"{len(species)} 種"),
        ("常見鳥種", top_species),
        ("地點分布", top_locations),
        ("紀錄期間", f"{dates[0][:10]} 至 {dates[-1][:10]}" if dates else ""),
    ]
    chart_url = None
    try:
        png = charts.render_chart(records)
        if png:
            chart_url = save_photo(png, "image/png")
    except Exception as exc:
        print(f"[error] 數據圖產生失敗：{exc}", flush=True)
    fallback = "生態資料分析（依你的觀察紀錄）\n" + "\n".join(
        f"{k}：{v}" for k, v in rows if v
    ) + "\n統計只依你在 LINE 存的紀錄，匯出 CSV 可以備份整理"
    card = flex_reply(
        "生態資料分析",
        flex_card(
            "生態資料分析",
            "依你的觀察紀錄統計",
            rows,
            buttons=[
                btn_message("匯出CSV"),
                btn_message("我的紀錄"),
                btn_uri("開啟網站", LINKS["home"]),
            ],
            note="統計只依你在 LINE 存的紀錄",
            image_url=asset_url("banner.png"),
        ),
        fallback,
        quick=[qr_message("匯出CSV"), qr_message("我的紀錄")],
    )
    if chart_url:
        return {
            "text": fallback,
            "messages": [
                image_message(chart_url),
                {"type": "text", "text": fallback,
                 "quickReply": {"items": card["quick"]}},
            ],
        }
    return card


def qr_reply():
    return make_reply(
        "QR Code 實境探索\n"
        f"到網站建立地點介紹或教材連結的 QR Code，現場掃描探索：{LINKS['qr']}\n"
        "這裡先提供網站入口，不假裝已產生現場 QR Code",
        quick=[qr_uri("開啟 QR 探索", LINKS["qr"]), qr_message("觀察點")],
    )


def handle_audio_event(event):
    """語音或音訊存成聲景紀錄，誠實說明不做自動鳥鳴辨識"""
    user_id = user_id_of(event)
    draft = {
        "species_zh": "聲景紀錄",
        "scientific": "",
        "clues": "使用者傳送的語音或音訊",
        "confidence": "",
        "source": "LINE聲景紀錄",
    }
    store.set_pending(user_id, {"stage": "location", "draft": draft})
    return make_reply(
        "已收到聲音，我先幫你存成一筆聲景紀錄\n"
        "目前不做自動鳥鳴辨識，這是後續擴充功能，你可以到網站鳥鳴區塊對照聆聽\n"
        "這段聲音是在哪裡錄的，可以打字、傳 LINE 位置，或點跳過",
        quick=[
            qr_location("傳送位置"),
            qr_postback("跳過地點", "action=skip_location"),
            qr_postback("取消記錄", "action=cancel_record"),
        ],
    )



def help_reply():
    """操作說明改成可點按鈕的卡片，使用者不用記指令、不用打字"""
    groups = [
        ("辨識與紀錄", "傳照片辨識，存成紀錄備份", [
            btn_message("拍照辨識"), btn_message("我的紀錄"),
            btn_message("匯出CSV"), btn_message("分析"),
        ]),
        ("查詢與問答", "點範例試試，鳥名可換成想查的鳥", [
            btn_message("圖鑑 白頭翁"), btn_message("鳥鳴 白頭翁"),
            btn_message("每日一鳥"), btn_message("AI問答"),
        ]),
        ("任務與學習", "邊玩邊認識校園鳥類", [
            btn_message("任務"), btn_message("闖關"),
            btn_message("觀察點"), btn_message("每日一鳥"),
        ]),
    ]
    bubbles = []
    for title, subtitle, buttons in groups:
        bubbles.append(flex_card(
            title, subtitle,
            [("怎麼用", "點下面的按鈕就可以，不用打字")],
            buttons=buttons,
            image_url=asset_url("banner.png"),
        ))
    fallback = (
        "操作說明：點卡片上的按鈕就可以，不用記指令\n"
        "辨識紀錄、查詢問答、任務學習三組，左右滑看更多\n"
        "想查別種鳥，把範例的白頭翁換成鳥名，例如圖鑑 麻雀"
    )
    return flex_reply(
        "操作說明", {"type": "carousel", "contents": bubbles}, fallback,
        quick=[qr_message("使用說明"), qr_uri("開啟網站", LINKS["home"])],
    )


GROUP_CORE_EXACT = {
    "使用說明", "說明", "怎麼用", "操作說明", "操作", "教學", "AI問答", "問答",
    "拍照辨識", "辨識", "我的紀錄", "紀錄", "匯出CSV", "分析", "任務", "尋寶任務",
    "闖關", "知識卡", "隨機一鳥", "觀察點", "QR", "每日一鳥", "分享紀錄卡", "關閉AI問答", "取消", "取消記錄", "記錄這筆", "記錄",
}
GROUP_CORE_PREFIX = ("圖鑑", "鳥鳴", "知識卡", "記錄 ", "完成任務", "聽鳥鳴")


def handle_text(event, text):
    user_id = user_id_of(event)
    t = (text or "").strip()
    if is_group(event):
        # 去掉 @BirdScope 羽見未來 這類提及文字
        t = re.sub(r"^@\S+(\s+\S+)?\s+", "", t) if mentioned_self(event) else t
        qa_open = store.get_state("qa_open", user_id, 0)
        busy = (
            store.get_pending(user_id)
            or store.get_state("quiz", user_id)
            or (qa_open and time.time() - qa_open < 300)
        )
        core = t in GROUP_CORE_EXACT or t.startswith(GROUP_CORE_PREFIX)
        if not mentioned_self(event) and not core and not busy:
            return None

    # 模式切換與取消優先，避免跟紀錄流程混線
    if t in ("嚴謹版", "嚴謹模式", "閒聊版", "閒聊模式", "一般版"):
        return make_reply(
            "直接打問題就好，例如白頭翁吃什麼",
            quick=[qr_message("每日一鳥"), qr_message("使用說明")],
        )
    if t in ("取消", "取消記錄"):
        if store.get_pending(user_id):
            store.set_pending(user_id, None)
            return "好，這筆先不記錄了，想記錄時再點「記錄這筆」就可以"
        return reply_for_text(t)
    if t in ("退出闖關", "結束闖關"):
        store.set_state("quiz", user_id, None)
        return "已退出知識闖關，想再玩打「闖關」就可以"

    # 正在記錄時，文字先給地點與備註流程
    pending = store.get_pending(user_id)
    if pending:
        return handle_pending_text(user_id, pending, t)

    # 闖關作答（只有編號或選項字母才吃，其他指令照常優先）
    quiz_state = store.get_state("quiz", user_id)
    if quiz_state and t in ("1", "2", "3", "a", "b", "c", "A", "B", "C"):
        return answer_quiz_reply(user_id, quiz_state, t)

    # 核心指令優先於問答模式
    if t in ("記錄這筆", "記錄"):
        draft = store.get_last_identification(user_id)
        if not draft:
            return (
                "還沒有可以記錄的辨識結果\n"
                "先傳一張鳥照片給我，或打「記錄 白頭翁」手動建一筆"
            )
        return start_record(user_id, dict(draft))

    manual = MANUAL_RECORD_RE.match(t)
    if manual:
        name = manual.group(1).strip()
        parsed = parse_identification(f"可能鳥種：{name}")
        draft = parsed or {"species_zh": name, "scientific": ""}
        draft.update({"clues": "", "confidence": "", "source": "LINE手動記錄"})
        return start_record(user_id, draft)

    if t in ("我的紀錄", "紀錄", "觀察紀錄", "看紀錄"):
        return my_records_reply(user_id)

    if t.replace(" ", "").lower() in ("匯出csv", "匯出", "下載csv", "下載紀錄"):
        return export_csv_reply(user_id)

    if t in ("換角度重拍", "重拍"):
        return "好，直接再傳一張就可以，盡量拍清楚全身和頭部特徵"

    guide_match = re.match(r"^(?:圖鑑|鳥類圖鑑)(?:[\s:：]+(.+))?$", t)
    if guide_match:
        return guide_search_reply((guide_match.group(1) or "").strip())

    sound_match = re.match(r"^(?:鳥鳴|聽鳥鳴|叫聲)(?:[\s:：]+(.+))?$", t)
    if sound_match:
        return sound_reply((sound_match.group(1) or "").strip())

    if t in ("分享紀錄卡", "紀錄卡", "分享卡"):
        return share_card_reply(user_id)
    if t in ("每日一鳥", "今日鳥", "每日鳥", "今天的鳥"):
        return daily_bird_reply()

    card_match = re.match(r"^(?:知識卡|隨機一鳥)(?:[\s:：]+(.+))?$", t)
    if card_match:
        return knowledge_card_reply((card_match.group(1) or "").strip())

    if t in ("任務", "尋寶", "尋寶任務", "生態尋寶任務"):
        return quest_reply(user_id)
    quest_match = re.match(r"^完成任務[\s:：]*(\d+)$", t)
    if quest_match:
        return complete_quest_reply(user_id, quest_match.group(1))

    if t in ("闖關", "知識闖關", "開始闖關"):
        return start_quiz_reply(user_id)

    if t in ("地圖", "觀察點", "觀察地圖", "淡江觀察點"):
        return map_reply()

    if t in ("分析", "生態分析", "資料分析", "生態資料分析", "數據圖", "折線圖", "圖表", "長條圖"):
        return analysis_reply(user_id)

    if t.upper() in ("QR", "QR探索", "QR CODE", "QRCODE"):
        return qr_reply()

    if t in ("關閉AI問答", "關閉問答", "結束問答", "關閉"):
        store.set_state("qa_open", user_id, 0)
        return make_reply(
            "AI問答已關閉，要再問打AI問答就好",
            quick=[qr_message("每日一鳥"), qr_message("操作說明")],
        )
    if t in ("AI問答", "問答", "AI 問答"):
        store.set_state("qa_open", user_id, time.time())
        return make_reply(
            "直接打問題就好\n"
            "例如白頭翁吃什麼、校園賞鳥要準備什麼",
            quick=[qr_message("每日一鳥"), qr_message("尋寶任務")],
        )

    # 明確的關鍵字指令走固定回覆，其餘文字進 AI 問答
    if t in ("使用說明", "說明", "怎麼用", "如何使用"):
        menu = asset_url("richmenu.png")
        if menu:
            return {"text": QUICK_HELP, "messages": [image_message(menu), {"type": "text", "text": QUICK_HELP}]}
        return QUICK_HELP
    if t in ("操作說明", "操作", "教學"):
        return help_reply()
    if t in ("辨識", "拍照", "拍照辨識", "這是什麼鳥", "照片"):
        return reply_for_text(t)

    store.set_state("qa_open", user_id, 0)
    return qa_reply(user_id, t)


def handle_postback(event):
    user_id = user_id_of(event)
    data = (event.get("postback") or {}).get("data", "")
    if data == "action=help":
        return HELP
    if data == "action=identify":
        return reply_for_text("拍照辨識")
    if data == "action=record_start":
        draft = store.get_last_identification(user_id)
        if not draft:
            return "還沒有可以記錄的辨識結果，先傳一張鳥照片給我"
        return start_record(user_id, dict(draft))
    if data == "action=cancel_record":
        store.set_pending(user_id, None)
        return "好，這筆先不記錄了"
    if data in ("action=skip_location", "action=skip_note"):
        pending = store.get_pending(user_id)
        if not pending:
            return "目前沒有正在記錄的鳥，先傳照片辨識或打「記錄 白頭翁」"
        return handle_pending_text(user_id, pending, "跳過")
    return None


def handle_event(event):
    """處理單一 LINE 事件，回傳要回覆的文字／物件或 None"""
    event_type = event.get("type")
    if event_type in ("follow", "join"):
        if event_type == "join":
            text = (
                "大家好，我是 BirdScope 羽見未來\n"
                "群組裡傳鳥照片我會辨識查證，點「記錄這筆」存成群組紀錄\n"
                "打「操作說明」點按鈕，或 @我 直接問問題\n"
                "平常聊天我會安靜，不會插話"
            )
            return make_reply(text, quick=[qr_message("操作說明"), qr_message("任務"), qr_message("我的紀錄")])
        banner = asset_url("banner.png")
        if banner:
            return {"text": WELCOME, "messages": [image_message(banner), {"type": "text", "text": WELCOME}]}
        return WELCOME
    if event_type == "postback":
        return handle_postback(event)
    if event_type == "message":
        message = event.get("message") or {}
        msg_type = message.get("type")
        if msg_type == "text":
            return handle_text(event, message.get("text", ""))
        if msg_type == "image":
            return handle_image_event(event)
        if msg_type == "location":
            return handle_location_message(event)
        if msg_type == "audio":
            return handle_audio_event(event)
        return "傳一張鳥的照片給我就可以辨識囉，也可以打「使用說明」看完整用法"
    return None


# ---------- HTTP 伺服器 ----------

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/healthz"):
            body = json.dumps(
                {"ok": True, "service": "birdscope-line-bot"}, ensure_ascii=False
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        asset_match = re.fullmatch(r"/assets/(banner|avatar|richmenu)\.png", self.path)
        if asset_match:
            base = os.path.dirname(os.path.abspath(__file__))
            for candidate in (
                os.path.join(base, asset_match.group(1) + ".png"),
                os.path.join(base, "assets", asset_match.group(1) + ".png"),
            ):
                if os.path.exists(candidate):
                    with open(candidate, "rb") as fh:
                        body = fh.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
            self.send_response(404)
            self.end_headers()
            return
        photo_match = re.fullmatch(r"/photo/([0-9a-f]{32})\.(jpg|png)", self.path)
        if photo_match:
            item = PHOTO_STORE.get(photo_match.group(1))
            if item and item[2] > time.time():
                body, mime, _exp = item
                self.send_response(200)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()
            return
        sound_match = re.fullmatch(r"/sound/([a-z][a-z0-9-]*)\.m4a", self.path)
        if sound_match:
            code = sound_match.group(1)
            if code not in sounds.SOUNDS:
                self.send_response(404)
                self.end_headers()
                return
            path, _duration = sounds.ensure_sound(code)
            if not path:
                self.send_response(503)
                self.end_headers()
                return
            with open(path, "rb") as fh:
                body = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", "audio/mp4")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(body)
            return
        match = re.fullmatch(r"/export/([0-9a-f]{32})\.csv", self.path)
        if match:
            path = store.export_file_path(match.group(1))
            if path:
                with open(path, "rb") as fh:
                    body = fh.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header(
                    "Content-Disposition",
                    'attachment; filename="birdscope-records.csv"',
                )
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        if self.path.rstrip("/") == "/eval-identify-20261222":
            # 暫時準確率測試入口，測完移除，token 只存雜湊、上限40次
            import hashlib as _hashlib
            token = self.headers.get("X-Eval-Token", "")
            if _hashlib.sha256(token.encode()).hexdigest() != "89e952d5f3473b55ba447510dc61be577806096f558e4d581606513c55d00185":
                self.send_response(403); self.end_headers(); return
            Handler._eval_count = getattr(Handler, "_eval_count", 0) + 1
            if Handler._eval_count > 40:
                self.send_response(429); self.end_headers(); return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 3000000:
                self.send_response(413); self.end_headers(); return
            image_bytes = self.rfile.read(length)
            mime = self.headers.get("Content-Type", "image/jpeg").split(";")[0]
            model_text = ask_gemini(image_bytes, mime)
            result = {"model": gemini_model(), "raw": model_text, "parsed": parse_identification(model_text) if model_text else None}
            body = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body); return
        if self.path.rstrip("/") != "/webhook":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b"{}"
        signature = self.headers.get("X-Line-Signature", "")
        if not verify_signature(body, signature):
            self.send_response(403)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")
        try:
            payload = json.loads(body.decode("utf-8") or "{}")
        except Exception:
            return
        for event in payload.get("events", []):
            try:
                reply = handle_event(event)
            except Exception as exc:
                print(f"[error] 處理事件失敗：{exc}", flush=True)
                reply = IDENTIFY_FALLBACK
            token = event.get("replyToken")
            if reply and token:
                line_reply(token, reply)

    def log_message(self, fmt, *args):
        print(f"[http] {fmt % args}", flush=True)


def _line_api(method, url, token, body=None, content_type="application/json"):
    data = None
    headers = {"Authorization": f"Bearer {token}"}
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return json.loads(raw.decode("utf-8")) if raw else {}


def ensure_richmenu():
    """啟動時確保預設圖文選單存在，她貼好 token 後選單自動出現，不必另外跑工具"""
    token = env("LINE_CHANNEL_ACCESS_TOKEN")
    if not token:
        print("[richmenu] 未設定 token，略過選單建立", flush=True)
        return
    try:
        try:
            current = _line_api(
                "GET", "https://api.line.me/v2/bot/user/all/richmenu", token
            )
            rid = current.get("richMenuId")
            if rid:
                detail = _line_api(
                    "GET", f"https://api.line.me/v2/bot/richmenu/{rid}", token
                )
                if detail.get("name") == "BirdScope 主選單":
                    print("[richmenu] 預設選單已存在，略過建立", flush=True)
                    return
        except Exception:
            pass
        created = _line_api(
            "POST",
            "https://api.line.me/v2/bot/richmenu",
            token,
            richmenu_payload(),
        )
        rid = created.get("richMenuId")
        base = os.path.dirname(os.path.abspath(__file__))
        image_path = os.path.join(base, "assets", "richmenu.png")
        if not os.path.exists(image_path):
            image_path = os.path.join(base, "richmenu.png")
        with open(image_path, "rb") as fh:
            _line_api(
                "POST",
                f"https://api-data.line.me/v2/bot/richmenu/{rid}/content",
                token,
                fh.read(),
                content_type="image/png",
            )
        _line_api(
            "POST",
            f"https://api.line.me/v2/bot/user/all/richmenu/{rid}",
            token,
            b"",
        )
        print("[richmenu] 預設選單建立完成", flush=True)
    except Exception as exc:
        print(f"[richmenu] 選單建立失敗，之後可再重啟重試：{exc}", flush=True)


def main():
    port = int(env("PORT") or "10000")
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"BirdScope LINE bot listening on port {port}", flush=True)
    threading.Thread(target=ensure_richmenu, daemon=True).start()
    threading.Thread(target=sounds.prewarm, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
