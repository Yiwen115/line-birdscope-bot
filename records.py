# -*- coding: utf-8 -*-
"""觀察紀錄儲存與 CSV 匯出

紀錄依 LINE userId 隔離，位置只存使用者主動打字或傳送的位置訊息，不自動追蹤
儲存先用本機 JSON 檔案：Render 免費服務重啟或重新部署可能清空，
所以 CSV 匯出就是備份方式，不要宣稱永久保存
匯出本身不呼叫 AI、不燒 token，下載連結 24 小時到期
"""

import csv
import io
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

TAIPEI = timezone(timedelta(hours=8))
EXPORT_TTL_SECONDS = 24 * 60 * 60
_LOCK = threading.Lock()

CSV_FIELDS = [
    "日期時間",
    "鳥種中文名",
    "學名",
    "查證線索",
    "信心",
    "地點",
    "緯度",
    "經度",
    "備註",
    "來源",
]


def _records_path():
    return os.environ.get("RECORDS_PATH") or os.path.join(
        os.path.dirname(__file__), "data", "records.json"
    )


def _export_dir():
    return os.environ.get("EXPORT_DIR") or os.path.join(
        os.path.dirname(__file__), "data", "exports"
    )


def now_taipei():
    return datetime.now(TAIPEI)


def _load():
    path = _records_path()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for section in (
                "records",
                "pending",
                "last_identification",
                "modes",
                "quest_progress",
                "quiz",
            ):
                data.setdefault(section, {})
            return data
    except Exception:
        pass
    return {
        "records": {},
        "pending": {},
        "last_identification": {},
        "modes": {},
        "quest_progress": {},
        "quiz": {},
    }


def _save(data):
    path = _records_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def save_last_identification(user_id, draft):
    """記住最近一次辨識結果，讓「記錄這筆」知道要存哪一筆"""
    if not user_id:
        return
    with _LOCK:
        data = _load()
        data["last_identification"][user_id] = draft
        _save(data)


def get_last_identification(user_id):
    with _LOCK:
        return _load()["last_identification"].get(user_id)


def set_pending(user_id, pending):
    with _LOCK:
        data = _load()
        if pending is None:
            data["pending"].pop(user_id, None)
        else:
            data["pending"][user_id] = pending
        _save(data)


def get_pending(user_id):
    with _LOCK:
        return _load()["pending"].get(user_id)


def add_record(user_id, draft):
    """存一筆觀察紀錄，回傳存好的紀錄"""
    record = {
        "id": uuid.uuid4().hex[:12],
        "datetime": now_taipei().strftime("%Y-%m-%d %H:%M:%S"),
        "species_zh": draft.get("species_zh", ""),
        "scientific": draft.get("scientific", ""),
        "clues": draft.get("clues", ""),
        "confidence": draft.get("confidence", ""),
        "location": draft.get("location", ""),
        "latitude": draft.get("latitude", ""),
        "longitude": draft.get("longitude", ""),
        "note": draft.get("note", ""),
        "source": draft.get("source", "LINE"),
    }
    with _LOCK:
        data = _load()
        data["records"].setdefault(user_id, []).append(record)
        data["pending"].pop(user_id, None)
        _save(data)
    return record


def get_state(section, user_id, default=None):
    """讀取依使用者隔離的狀態（模式、任務進度、闖關進度）"""
    with _LOCK:
        return _load().get(section, {}).get(user_id, default)


def set_state(section, user_id, value):
    with _LOCK:
        data = _load()
        if value is None:
            data.setdefault(section, {}).pop(user_id, None)
        else:
            data.setdefault(section, {})[user_id] = value
        _save(data)


def list_records(user_id, limit=None):
    with _LOCK:
        records = list(_load()["records"].get(user_id, []))
    records.sort(key=lambda r: r.get("datetime", ""), reverse=True)
    return records[:limit] if limit else records


def build_csv_bytes(records):
    """產生 CSV，UTF-8 加 BOM，Excel 開中文不亂碼，舊到新排序方便整理"""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(CSV_FIELDS)
    for r in sorted(records, key=lambda x: x.get("datetime", "")):
        writer.writerow(
            [
                r.get("datetime", ""),
                r.get("species_zh", ""),
                r.get("scientific", ""),
                r.get("clues", ""),
                r.get("confidence", ""),
                r.get("location", ""),
                r.get("latitude", ""),
                r.get("longitude", ""),
                r.get("note", ""),
                r.get("source", ""),
            ]
        )
    return output.getvalue().encode("utf-8-sig")


def create_export(user_id):
    """產生 CSV 檔並回傳 (token, 筆數)，沒有紀錄回傳 (None, 0)"""
    records = list_records(user_id)
    if not records:
        return None, 0
    token = uuid.uuid4().hex
    export_dir = _export_dir()
    os.makedirs(export_dir, exist_ok=True)
    path = os.path.join(export_dir, f"{token}.csv")
    with open(path, "wb") as fh:
        fh.write(build_csv_bytes(records))
    return token, len(records)


def export_file_path(token):
    """驗證匯出 token 與到期時間，回傳檔案路徑或 None"""
    if not re.fullmatch(r"[0-9a-f]{32}", token or ""):
        return None
    path = os.path.join(_export_dir(), f"{token}.csv")
    try:
        if time.time() - os.path.getmtime(path) > EXPORT_TTL_SECONDS:
            os.remove(path)
            return None
    except OSError:
        return None
    return path if os.path.exists(path) else None
