# -*- coding: utf-8 -*-
"""圖文選單定義：自訂版面，不是六格均分

2500x1686，左側大區塊（0-1000，全高）放主功能「拍照辨識」
右側（1000-2500）上下兩列、左右兩欄放圖鑑、AI問答、任務、紀錄
鳥鳴、知識卡、闖關、分析、地圖與使用說明不佔選單格，放在歡迎訊息、關鍵字與快速回覆
連結集中讀 config.LINKS，錨點確認後改 config 即可
"""

from config import LINKS

# (標籤, bounds, action)
AREAS = [
    (
        "拍照辨識",
        {"x": 0, "y": 0, "width": 1000, "height": 1686},
        {"type": "message", "text": "拍照辨識"},
    ),
    (
        # 圖鑑傳訊息給機器人提示搜尋格式，回覆附網站圖鑑連結
        "鳥類圖鑑",
        {"x": 1000, "y": 0, "width": 750, "height": 843},
        {"type": "message", "text": "圖鑑"},
    ),
    (
        "AI問答",
        {"x": 1750, "y": 0, "width": 750, "height": 843},
        {"type": "message", "text": "AI問答"},
    ),
    (
        "尋寶任務",
        {"x": 1000, "y": 843, "width": 750, "height": 843},
        {"type": "message", "text": "尋寶任務"},
    ),
    (
        # 我的紀錄改傳訊息給機器人，列出 LINE 紀錄並可選匯出 CSV，
        # 回覆裡會附網站紀錄連結
        "我的紀錄",
        {"x": 1750, "y": 843, "width": 750, "height": 843},
        {"type": "message", "text": "我的紀錄"},
    ),
]


def richmenu_payload():
    return {
        "size": {"width": 2500, "height": 1686},
        "selected": True,
        "name": "BirdScope 主選單",
        "chatBarText": "選單",
        "areas": [
            {"bounds": bounds, "action": action}
            for _label, bounds, action in AREAS
        ],
    }
