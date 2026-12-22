# -*- coding: utf-8 -*-
"""BirdScope 羽見未來 LINE 機器人設定

LINE 官方帳號：BirdScope 羽見未來，基本 ID @743bwrvf，輕用量免費方案
網站是單頁網站，各區塊錨點已查證，連結集中在這裡一處管理
"""

SITE_HOME = "https://yiwen115.github.io/-bird/"

LINKS = {
    "home": SITE_HOME,
    "identify": SITE_HOME + "#identify",   # AI 鳥類照片辨識
    "guide": SITE_HOME + "#discover",      # 鳥類圖鑑
    "record": SITE_HOME + "#records",      # 觀察紀錄
    "sound": SITE_HOME + "#sound",         # 鳥鳴與聲景
    "quest": SITE_HOME + "#learn",         # 尋寶任務與學習
    # 地圖與 QR 的專屬錨點尚未查證，先連首頁，不要自創網址
    "map": SITE_HOME,
    "qr": SITE_HOME + "#learn",
}
