# -*- coding: utf-8 -*-
"""鳥聲音源：Wikimedia Commons 自由授權錄音，轉 m4a 供 LINE 直接播放

每個音源都查證過物種、檔案、錄製者與授權（2026-12-22 以 Commons API 查證）
斯氏繡眼與紅嘴黑鵯在 Commons 查不到可確認的鳴聲錄音，誠實不提供，不用錯物種聲音
LINE audio 訊息需要 m4a 與 duration 毫秒，後端下載原檔、截前 30 秒轉檔快取
"""

import json
import os
import re
import shutil
import subprocess
import time
import tempfile
import threading
import urllib.request

MAX_SECONDS = 30
MAX_DOWNLOAD_BYTES = 40 * 1024 * 1024

# code -> 音源資料，code 只允許小寫英文字母與連字號，路由白名單防路徑穿越
SOUNDS = {
    "light-vented-bulbul": {
        "zh": "白頭翁",
        "file": "Pycnonotus sinensis call.ogg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a7/Pycnonotus_sinensis_call.ogg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Pycnonotus_sinensis_call.ogg",
        "recordist": "The Nature Box",
        "license": "CC0",
        "note": "高雄錄製的白頭翁鳴叫",
    },
    "tree-sparrow": {
        "zh": "麻雀",
        "file": "Passer montanus.ogg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/8/83/Passer_montanus.ogg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Passer_montanus.ogg",
        "recordist": "Vladimir Yu. Arkhipov",
        "license": "CC BY-SA 3.0",
        "note": "多隻麻雀的叫聲",
    },
    "malayan-night-heron": {
        "zh": "黑冠麻鷺",
        "file": "黑冠麻鷺叫聲.ogg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/7/7d/%E9%BB%91%E5%86%A0%E9%BA%BB%E9%B7%BA%E5%8F%AB%E8%81%B2.ogg",
        "page_url": "https://commons.wikimedia.org/wiki/File:%E9%BB%91%E5%86%A0%E9%BA%BB%E9%B7%BA%E5%8F%AB%E8%81%B2.ogg",
        "recordist": "Ianbu",
        "license": "CC BY-SA 3.0",
        "note": "台北錄製的黑冠麻鷺叫聲",
    },
    "taiwan-barbet": {
        "zh": "五色鳥",
        "file": "Psilopogon nuchalis singing.webm",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/6/68/Psilopogon_nuchalis_singing.webm",
        "page_url": "https://commons.wikimedia.org/wiki/File:Psilopogon_nuchalis_singing.webm",
        "recordist": "Gulumeemee",
        "license": "CC BY-SA 4.0",
        "note": "台北錄製的五色鳥鳴唱，取影片音軌",
    },
    "black-drongo": {
        "zh": "大卷尾",
        "file": "Black Drongo.ogg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/7/75/Black_Drongo.ogg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Black_Drongo.ogg",
        "recordist": "Gypsypkd",
        "license": "Public domain",
        "note": "大卷尾鳴叫",
    },
    "spotted-dove": {
        "zh": "珠頸斑鳩",
        "file": "Spotted dove (Spilopelia chinensis) 20190902 080122.wav",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a6/Spotted_dove_%28Spilopelia_chinensis%29_20190902_080122.wav",
        "page_url": "https://commons.wikimedia.org/wiki/File:Spotted_dove_(Spilopelia_chinensis)_20190902_080122.wav",
        "recordist": "Manoj Karingamadathil",
        "license": "CC BY-SA 4.0",
        "note": "珠頸斑鳩鳴叫",
    },
    "night-heron": {
        "zh": "夜鷺",
        "file": "Nycticorax nycticorax - Black-crowned Night Heron - XC99573.ogg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/f/f6/Nycticorax_nycticorax_-_Black-crowned_Night_Heron_-_XC99573.ogg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Nycticorax_nycticorax_-_Black-crowned_Night_Heron_-_XC99573.ogg",
        "recordist": "Jonathon Jongsma",
        "license": "CC BY-SA 3.0",
        "note": "夜鷺停棲鳴叫",
    },
    "little-egret": {
        "zh": "小白鷺",
        "file": "Canto de la garceta común.ogg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/4/4d/Canto_de_la_garceta_com%C3%BAn.ogg",
        "page_url": "https://commons.wikimedia.org/wiki/File:Canto_de_la_garceta_com%C3%BAn.ogg",
        "recordist": "Sternanita3",
        "license": "CC BY-SA 4.0",
        "note": "小白鷺鳴叫",
    },
}

CODE_BY_ZH = {info["zh"]: code for code, info in SOUNDS.items()}
# 內建但 Commons 查不到可確認鳴聲錄音的物種，誠實退回文字加網站連結
NO_SOUND_ZH = ("斯氏繡眼", "紅嘴黑鵯")

_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(code):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(code, threading.Lock())


def cache_dir():
    path = os.environ.get("SOUND_CACHE_DIR") or os.path.join(
        tempfile.gettempdir(), "birdscope-sounds"
    )
    os.makedirs(path, exist_ok=True)
    return path


def ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def probe_duration_ms(path, exe=None):
    """用 ffmpeg -i 解析 Duration，回傳毫秒，失敗回 None"""
    exe = exe or ffmpeg_exe()
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-i", path], capture_output=True, text=True, timeout=30
        )
    except Exception:
        return None
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
    if not match:
        return None
    hours, minutes, seconds = int(match.group(1)), int(match.group(2)), float(match.group(3))
    return int(round((hours * 3600 + minutes * 60 + seconds) * 1000))


def _download(url, dest):
    # Wikimedia 對連續下載會回 429，退避重試
    last_exc = None
    for attempt, wait in enumerate((0, 5, 15, 30)):
        if wait:
            time.sleep(wait)
        try:
            _download_once(url, dest)
            return
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code != 429:
                raise
    raise last_exc


def _download_once(url, dest):
    req = urllib.request.Request(
        url, headers={"User-Agent": "BirdScopeBot/1.0 (educational LINE bot; contact via LINE @743bwrvf)"}
    )
    total = 0
    with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as fh:
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_DOWNLOAD_BYTES:
                raise ValueError("音源檔案過大")
            fh.write(chunk)
    if total == 0:
        raise ValueError("音源下載為空")


def _convert(src, dest, exe):
    tmp = dest + ".tmp.m4a"
    cmd = [
        exe, "-y", "-i", src,
        "-t", str(MAX_SECONDS),
        "-vn", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "1",
        "-movflags", "+faststart",
        tmp,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
        raise RuntimeError(f"ffmpeg 轉檔失敗：{(proc.stderr or '')[-300:]}")
    os.replace(tmp, dest)


def ensure_sound(code):
    """確保 m4a 快取存在，回傳 (檔案路徑, duration毫秒)，失敗回 (None, None) 不拋例外"""
    if code not in SOUNDS:
        return None, None
    info = SOUNDS[code]
    folder = cache_dir()
    dest = os.path.join(folder, code + ".m4a")
    meta_path = os.path.join(folder, code + ".json")
    with _lock_for(code):
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            try:
                with open(meta_path, encoding="utf-8") as fh:
                    duration = int(json.load(fh)["duration_ms"])
                return dest, duration
            except Exception:
                duration = probe_duration_ms(dest)
                if duration:
                    return dest, duration
        exe = ffmpeg_exe()
        if not exe:
            print("[sound] 找不到 ffmpeg，鳥聲退回文字", flush=True)
            return None, None
        src = os.path.join(folder, code + ".src")
        try:
            _download(info["source_url"], src)
            _convert(src, dest, exe)
            duration = probe_duration_ms(dest, exe)
            if not duration:
                raise RuntimeError("無法計算 duration")
            with open(meta_path, "w", encoding="utf-8") as fh:
                json.dump({"duration_ms": duration}, fh)
            print(f"[sound] {info['zh']} m4a 快取完成 {duration}ms", flush=True)
            return dest, duration
        except Exception as exc:
            print(f"[sound] {info['zh']} 音源準備失敗，退回文字：{exc}", flush=True)
            return None, None
        finally:
            try:
                os.remove(src)
            except OSError:
                pass


def prewarm():
    """啟動後背景預先準備全部音源，第一位使用者不用等下載轉檔"""
    for code in SOUNDS:
        ensure_sound(code)
        time.sleep(2)
