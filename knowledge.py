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



# 學名對照表：辨識後由後端查表帶入，不讓AI憑記憶寫學名
# 只收錄台灣常見與特有種，查不到就不顯示學名，不硬湊
SCIENTIFIC_NAMES = {
    "白頭翁": "Pycnonotus sinensis", "烏頭翁": "Pycnonotus taivanus",
    "麻雀": "Passer montanus", "樹雀": "Passer montanus",
    "綠繡眼": "Zosterops simplex", "斯氏繡眼": "Zosterops simplex",
    "腹斑綠繡眼": "Zosterops simplex", "繡眼": "Zosterops simplex",
    "黑冠麻鷺": "Gorsachius melanolophus", "紅嘴黑鵯": "Hypsipetes leucocephalus",
    "五色鳥": "Psilopogon nuchalis", "臺灣擬啄木": "Psilopogon nuchalis",
    "台灣擬啄木": "Psilopogon nuchalis", "大卷尾": "Dicrurus macrocercus",
    "小卷尾": "Dicrurus aeneus", "灰卷尾": "Dicrurus leucophaeus",
    "珠頸斑鳩": "Spilopelia chinensis", "紅鳩": "Spilopelia tranquebarica",
    "金背鳩": "Streptopelia orientalis", "夜鷺": "Nycticorax nycticorax",
    "小白鷺": "Egretta garzetta", "中白鷺": "Ardea intermedia",
    "大白鷺": "Ardea alba", "黃頭鷺": "Bubulcus coromandus",
    "蒼鷺": "Ardea cinerea", "紫鷺": "Ardea purpurea",
    "喜鵲": "Pica serica", "歐亞喜鵲": "Pica pica",
    "樹鵲": "Dendrocitta formosae", "臺灣藍鵲": "Urocissa caerulea",
    "台灣藍鵲": "Urocissa caerulea", "松鴉": "Garrulus glandarius",
    "巨嘴鴉": "Corvus macrorhynchos", "小嘴鴉": "Corvus corone",
    "家燕": "Hirundo rustica", "洋燕": "Hirundo tahitica",
    "赤腰燕": "Cecropis striolata", "棕沙燕": "Riparia chinensis",
    "小雨燕": "Apus nipalensis", "野鴿": "Columba livia", "岩鴿": "Columba livia",
    "白尾八哥": "Acridotheres javanicus", "林八哥": "Acridotheres grandis",
    "家八哥": "Acridotheres tristis", "八哥": "Acridotheres cristatellus",
    "黑領椋鳥": "Gracupica nigricollis", "灰背椋鳥": "Sturnia sinensis",
    "絲光椋鳥": "Spodiopsar sericeus", "灰椋鳥": "Spodiopsar cineraceus",
    "紅耳鵯": "Pycnonotus jocosus", "白環鸚嘴鵯": "Spizixos semitorques",
    "翠鳥": "Alcedo atthis", "白鶺鴒": "Motacilla alba",
    "灰鶺鴒": "Motacilla cinerea", "褐頭鷦鶯": "Prinia inornata",
    "灰頭鷦鶯": "Prinia flaviventris", "粉紅鸚嘴": "Sinosuthora webbiana",
    "山紅頭": "Cyanoderma ruficeps", "小彎嘴": "Pomatorhinus musicus",
    "大彎嘴": "Erythrogenys erythrocnemis", "繡眼畫眉": "Alcippe morrisonia",
    "白耳畫眉": "Heterophasia auricularis", "冠羽畫眉": "Yuhina brunneiceps",
    "藪鳥": "Liocichla steerii", "黃胸藪眉": "Liocichla steerii",
    "綠畫眉": "Erpornis zantholeuca", "紅頭山雀": "Aegithalos concinnus",
    "青背山雀": "Parus monticolus", "赤腹山雀": "Sittiparus castaneoventris",
    "黃山雀": "Machlolophus holsti", "茶腹鳾": "Sitta europaea",
    "小啄木": "Yungipicus canicapillus", "領角鴞": "Otus lettia",
    "黃嘴角鴞": "Otus spilocephalus", "褐鷹鴞": "Ninox scutulata",
    "鳳頭蒼鷹": "Accipiter trivirgatus", "松雀鷹": "Accipiter virgatus",
    "黑鳶": "Milvus migrans", "大冠鷲": "Spilornis cheela",
    "紅隼": "Falco tinnunculus", "遊隼": "Falco peregrinus",
    "黑翅鳶": "Elanus caeruleus", "臺灣竹雞": "Bambusicola sonorivox",
    "台灣竹雞": "Bambusicola sonorivox", "藍腹鷴": "Lophura swinhoii",
    "帝雉": "Syrmaticus mikado", "環頸雉": "Phasianus colchicus",
    "紅冠水雞": "Gallinula chloropus", "白腹秧雞": "Amaurornis phoenicurus",
    "小鸊鷉": "Tachybaptus ruficollis", "鸕鶿": "Phalacrocorax carbo",
    "黑面琵鷺": "Platalea minor", "小燕鷗": "Sternula albifrons",
    "紅嘴鷗": "Chroicocephalus ridibundus", "高蹺鴴": "Himantopus himantopus",
    "小環頸鴴": "Charadrius dubius", "東方環頸鴴": "Charadrius alexandrinus",
    "金斑鴴": "Pluvialis fulva", "磯鷸": "Actitis hypoleucos",
    "青足鷸": "Tringa nebularia", "鷹斑鷸": "Tringa glareola",
    "彩鷸": "Rostratula benghalensis", "燕鴴": "Glareola maldivarum",
    "白腰文鳥": "Lonchura striata", "斑文鳥": "Lonchura punctulata",
    "黑頭文鳥": "Lonchura atricapilla", "金翅雀": "Chloris sinica",
    "灰頭黑臉鵐": "Emberiza spodocephala", "野鴝": "Calliope calliope",
    "藍尾鴝": "Tarsiger cyanurus", "黃尾鴝": "Phoenicurus auroreus",
    "鉛色水鶇": "Phoenicurus fuliginosus", "紫嘯鶇": "Myophonus insularis",
    "白腹鶇": "Turdus pallidus", "赤腹鶇": "Turdus chrysolaus",
    "虎鶇": "Zoothera aurea", "烏鶇": "Turdus mandarinus",
    "栗背林鴝": "Tarsiger johnstoniae", "火冠戴菊": "Regulus goodfellowi",
    "紋翼畫眉": "Actinodura morrisoniana", "臺灣噪眉": "Trochalopteron morrisonianum",
    "台灣噪眉": "Trochalopteron morrisonianum", "白喉噪眉": "Pterorhinus ruficeps",
    "棕噪眉": "Pterorhinus poecilorhynchus", "紅尾伯勞": "Lanius cristatus",
    "棕背伯勞": "Lanius schach", "黃鸝": "Oriolus chinensis",
    "朱鸝": "Oriolus traillii", "黑枕藍鶲": "Hypothymis azurea",
    "黃腹琉璃": "Niltava vivida", "白腹琉璃": "Cyanoptila cyanomelana",
    "寬嘴鶲": "Muscicapa dauurica", "灰斑鶲": "Muscicapa griseisticta",
    "極北柳鶯": "Phylloscopus borealis", "黃眉柳鶯": "Phylloscopus inornatus",
    "冠紋柳鶯": "Phylloscopus reguloides", "深山鶯": "Horornis acanthizoides",
    "小鶯": "Horornis fortipes", "臺灣叢樹鶯": "Locustella alishanensis",
    "台灣叢樹鶯": "Locustella alishanensis",
}


def lookup_scientific(name):
    """依中文名查學名，查不到回傳空字串，不採用AI自行寫的學名"""
    name = (name or "").strip().replace("臺", "台")
    if not name:
        return ""
    for bird in BIRDS:
        names = [bird["zh"]] + bird.get("aliases", [])
        if name in [n.replace("臺", "台") for n in names]:
            return bird["scientific"]
    if name in SCIENTIFIC_NAMES:
        return SCIENTIFIC_NAMES[name]
    # 容許前後多字，例如「台灣喜鵲」對到「喜鵲」，取最長符合
    hits = [k for k in SCIENTIFIC_NAMES if k.replace("臺", "台") in name]
    if hits:
        return SCIENTIFIC_NAMES[max(hits, key=len)]
    return ""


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
