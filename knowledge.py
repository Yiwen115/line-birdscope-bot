# -*- coding: utf-8 -*-
"""程式內建的台灣常見鳥種資料、觀察點、尋寶任務與闖關題庫

只寫基本且可靠的特徵，不寫保育等級等需要即時查證的精確資料
圖鑑搜尋查不到內建資料時才用 Gemini，並標明是 AI 整理、建議查證
"""

BIRDS = [
    {
        "zh": "白頭翁",
        "scientific": "Pycnonotus sinensis",
        "appearance": "頭頂白色、臉頰有黑斑，身體橄欖綠色",
        "diet": "果實、花蜜與昆蟲",
        "habitat": "校園、公園、農田與住家附近的樹叢",
        "sound": "清脆多變的鳴叫，常在清晨聽到",
        "tip": "先看頭頂那一塊白，再對照臉頰黑斑",
    },
    {
        "zh": "麻雀",
        "scientific": "Passer montanus",
        "appearance": "體型小，頭頂栗褐色，臉頰有黑斑，喉部黑色",
        "diet": "種子、穀物與昆蟲",
        "habitat": "城市、校園、農田，幾乎到處都有",
        "sound": "短促的啾啾聲，成群時很熱鬧",
        "tip": "臉頰黑斑是和近似種分開的重點",
    },
    {
        "zh": "斯氏繡眼",
        "aliases": ["綠繡眼", "繡眼"],
        "scientific": "Zosterops simplex",
        "appearance": "體型很小，背部黃綠色，眼睛周圍有白色眼圈",
        "diet": "花蜜、果實與小昆蟲",
        "habitat": "公園、校園與庭院的樹冠層，常成群活動",
        "sound": "細小清脆的叫聲，常邊飛邊叫",
        "tip": "白色眼圈是最容易認的特徵",
    },
    {
        "zh": "黑冠麻鷺",
        "scientific": "Gorsachius melanolophus",
        "appearance": "體型較大，頭頂黑色羽冠，背部栗褐色有細紋，嘴粗長",
        "diet": "蚯蚓、昆蟲與小型動物，常在草地啄食",
        "habitat": "校園草地、公園與林下，黃昏較活躍",
        "sound": "低沉的鳴叫，不常聽到",
        "tip": "在草地上慢慢走、脖子伸長找蚯蚓的常是牠",
    },
    {
        "zh": "紅嘴黑鵯",
        "scientific": "Hypsipetes leucocephalus",
        "appearance": "全身黑色，嘴與腳鮮紅色，頭部有蓬鬆羽冠",
        "diet": "果實與昆蟲",
        "habitat": "山區與丘陵樹林，也會到校園與公園",
        "sound": "像貓叫的喵喵聲，很有辨識度",
        "tip": "黑身配紅嘴紅腳，聽到喵聲先找牠",
    },
    {
        "zh": "五色鳥",
        "aliases": ["臺灣擬啄木", "台灣擬啄木"],
        "scientific": "Psilopogon nuchalis",
        "appearance": "身體綠色，頭部有紅、黃、藍、黑等顏色，嘴粗短",
        "diet": "果實與昆蟲",
        "habitat": "低海拔樹林、校園與公園的大樹",
        "sound": "規律的敲木魚聲，咕咕咕連續鳴叫",
        "tip": "先聽敲木魚聲，再往樹冠找綠色身影，牠是台灣特有種",
    },
    {
        "zh": "大卷尾",
        "scientific": "Dicrurus macrocercus",
        "appearance": "全身黑色帶藍色光澤，尾羽末端分叉上捲",
        "diet": "昆蟲，常在空中捕食",
        "habitat": "農田、校園與公園，常停在電線或樹梢",
        "sound": "多變的鳴叫，也會模仿其他聲音",
        "tip": "看尾巴分叉的形狀最準",
    },
    {
        "zh": "珠頸斑鳩",
        "scientific": "Spilopelia chinensis",
        "appearance": "身體灰褐色，頸側有黑底白點的斑紋，像戴珍珠項鍊",
        "diet": "種子與穀物，常在地面啄食",
        "habitat": "校園、公園、農田與城市綠地",
        "sound": "低沉規律的咕咕聲",
        "tip": "頸側的珍珠斑紋是招牌特徵",
    },
    {
        "zh": "夜鷺",
        "scientific": "Nycticorax nycticorax",
        "appearance": "頭頂與背部黑灰色，腹部白色，眼睛紅色，嘴粗長黑色",
        "diet": "魚、蛙與水邊小動物，黃昏夜間覓食",
        "habitat": "河邊、池塘、濕地與校園水池邊",
        "sound": "粗啞的呱叫聲，常在黃昏飛過時聽到",
        "tip": "紅眼睛加粗黑嘴，黃昏在水邊等牠",
    },
    {
        "zh": "小白鷺",
        "scientific": "Egretta garzetta",
        "appearance": "全身白色，嘴黑色，腳黑色但腳趾黃色",
        "diet": "魚蝦與水邊小動物",
        "habitat": "河邊、池塘、濕地與稻田",
        "sound": "不常鳴叫，偶爾發出粗啞叫聲",
        "tip": "黑嘴加黃腳趾，和其他白鷺分開的重點",
    },
]


def find_bird(name):
    name = (name or "").strip()
    if not name:
        return None
    for bird in BIRDS:
        names = [bird["zh"]] + bird.get("aliases", [])
        if name in names or any(n in name for n in names):
            return bird
    return None


SPOTS = [
    ("蛋捲廣場", "淡江校園觀察點之一，適合從開闊處觀察樹冠與草地活動的鳥"),
    ("宮燈大道", "淡江校園觀察點之一，林蔭步道適合邊走邊聽鳥鳴、找樹上活動的鳥"),
    ("金雞母周邊", "淡江校園觀察點之一，可留意草地與灌叢邊覓食的鳥"),
]

QUESTS = [
    (1, "拍到一隻鳥並記錄", "傳照片辨識後點記錄這筆，或手動記錄一筆"),
    (2, "認識一種台灣特有種", "打圖鑑搜尋或知識卡，找一種特有種看牠的特徵"),
    (3, "聽一次鳥鳴", "打鳥鳴加鳥名，到網站聽鳥鳴並對照叫聲"),
    (4, "走訪一個觀察點", "到蛋捲廣場、宮燈大道或金雞母周邊任一處找鳥"),
    (5, "完成知識闖關", "打闖關完成三題，答錯也沒關係看解析學起來"),
]

QUIZ = [
    {
        "question": "頭頂白色、臉頰有黑斑，校園裡很常見的是哪一種鳥",
        "options": ["白頭翁", "夜鷺", "小白鷺"],
        "answer": 0,
        "explain": "白頭翁頭頂白色、臉頰黑斑，是校園與公園最常見的鳥之一",
    },
    {
        "question": "眼睛周圍有白色眼圈、體型很小、常成群在樹冠活動的是",
        "options": ["黑冠麻鷺", "斯氏繡眼", "珠頸斑鳩"],
        "answer": 1,
        "explain": "斯氏繡眼就是大家常說的綠繡眼，白色眼圈是招牌特徵",
    },
    {
        "question": "黃昏在草地上慢慢走、伸長脖子找蚯蚓的大型鳥常是",
        "options": ["麻雀", "五色鳥", "黑冠麻鷺"],
        "answer": 2,
        "explain": "黑冠麻鷺常在校園草地啄食蚯蚓，黃昏比較活躍",
    },
]
