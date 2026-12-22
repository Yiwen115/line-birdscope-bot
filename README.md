# BirdScope 羽見未來 LINE 官方帳號後端

正式品牌入口，照共學小幫手的方法做的獨立專案：
Render 免費 Web Service + GitHub + Gemini 真 AI
不要和共學小幫手共用程式、Render 服務或金鑰

## 帳號資料（已建立）

- 帳號名稱：BirdScope 羽見未來
- 基本 ID：@743bwrvf
- 方案：輕用量免費方案
- 狀態訊息：傳鳥照片，AI 給線索陪你查證（已設定）
- 網站連結：https://yiwen115.github.io/-bird/（已設定）
- 自我介紹：BirdScope 是以賞鳥為入口的城市鄰近綠色微旅探索平台，傳一張鳥的照片，AI 會給你可能鳥種與查證線索，再連到圖鑑、鳥鳴與觀察紀錄，陪你步行探索身邊的自然，家人朋友一起完成尋寶任務
- 類別：教育／生態保育
- 大頭貼：assets/avatar.png（640x640，黃色圓角方塊白鳥加 BirdScope 字樣）
- 背景圖：assets/banner.png（1080x878，薰衣草底加品牌字樣與定位文字）
- 圖文選單：assets/richmenu.png（2500x1686）

視覺沿用網站識別：黃底白鳥、黑色 Bird 加藍色 Scope 加珊瑚紅圓點、
深海軍藍文字、淺薰衣草紫底、亮黃與珊瑚紅強調、特粗黑體大標題
版面乾淨留白細線，不用漸變發光
尚未取得 LINE 認證帳號徽章，那需要另外審核，不要宣稱已認證

## 網站功能與 LINE 對應

網站保留，LINE 官方帳號有同樣的所有功能，再加 AI 問答

| 網站功能 | LINE 用法 |
| --- | --- |
| AI 鳥類照片辨識 #identify | 直接傳鳥照片，Flex 卡片回可能鳥種、查證線索與圖鑑按鈕 |
| 全球鳥類圖鑑 #discover | 打「圖鑑 白頭翁」回 Flex 鳥種卡，內建查不到才用 Gemini 並標明 AI 整理 |
| 鳥類 AI 助理 | 直接打問題 AI 問答，打「嚴謹版」嚴謹查證、打「閒聊版」回一般問答 |
| 全球生態觀察地圖、淡江三個觀察點 | 打「觀察點」回蛋捲廣場、宮燈大道、金雞母周邊介紹與網站地圖連結 |
| 數位生態調查紀錄 #records | 辨識後點「記錄這筆」或打「記錄 白頭翁」，問地點備註存紀錄 |
| 我的觀察清單 | 打「我的紀錄」Flex 卡片列最近紀錄，可匯出 CSV |
| 鳥鳴與環境聲景 #sound | 打「鳥鳴 白頭翁」直接在 LINE 播放鳥聲音訊，傳語音存成聲景紀錄 |
| 鳥類知識卡 #learn | 打「知識卡」隨機或指定鳥種，Flex 文字知識卡 |
| 生態尋寶任務 #learn | 打「任務」列清單，打「完成任務 編號」保存進度 |
| 鳥類知識闖關 #learn | 打「闖關」三題選擇題互動計分給解析 |
| QR Code 實境探索 | 打「QR」回網站 QR 探索入口說明 |
| 生態資料分析 | 打「分析」依自己的紀錄統計總筆數、鳥種數、常見鳥種、地點分布 |

連結集中在 config.py，使用查證過的真實錨點：
辨識 #identify、圖鑑 #discover、紀錄 #records、鳥鳴 #sound、任務與學習 #learn
地圖與 QR 專屬錨點未查證前先連首頁或學習區，不自創網址

## 記錄與 CSV 匯出

- 辨識回覆附快速回覆「記錄這筆」「換角度重拍」「查圖鑑」
- 記錄流程依序問地點（打字、傳 LINE 位置、或跳過）與備註（可跳過），可取消
- 手動記錄：打「記錄 白頭翁」
- 打「我的紀錄」列最近紀錄，打「匯出CSV」產生真正的 CSV 檔並回下載連結
  連結 24 小時到期，匯出不呼叫 AI、不燒 token
- CSV 欄位：日期時間、鳥種中文名、學名、查證線索、信心、地點、緯度、經度、備註、來源
  UTF-8 加 BOM，Excel 開啟中文不亂碼
- 紀錄、模式、任務進度、闖關狀態都依 LINE userId 隔離
- 位置只存使用者主動打字或傳送的，不自動追蹤

## 呈現方式

- 辨識結果、圖鑑查詢、知識卡、尋寶任務、我的紀錄、分析結果用 Flex Message 卡片
  標題、欄位、按鈕連網站或觸發記錄與匯出，Flex 失敗自動退回純文字
- 一般問答用文字加快速回覆按鈕，核心指令優先於問答模式，不跟紀錄流程混線
- 歡迎訊息介紹辨識、圖鑑、問答、任務、紀錄 CSV 與網站連結，
  並寫明辨識為查證線索、紀錄隔離與位置使用邊界

## 圖文選單（自訂版面）

2500x1686，左側大區塊黃底放主功能，右側四區薰衣草底，格線與點按區域對齊

- 左側大區塊（0-1000，全高）拍照辨識：傳訊息提示直接傳照片
- 右上左 鳥類圖鑑：傳訊息「圖鑑」，提示搜尋格式並附網站圖鑑連結
- 右上右 AI 問答：傳訊息「AI問答」，提示直接打問題
- 右下左 尋寶任務：傳訊息「尋寶任務」，列任務與個人進度
- 右下右 我的紀錄：傳訊息「我的紀錄」，列紀錄並可匯出 CSV

鳥鳴、知識卡、闖關、分析、地圖與使用說明放在歡迎訊息、關鍵字與快速回覆

## 誠實邊界

- 辨識是查證線索不是保證答案，不宣稱百分之百正確，低信心明說不確定
- 沒有 Gemini 金鑰或呼叫失敗時誠實回覆暫時無法辨識或問答，不編造鳥種與答案
- 圖鑑 824 種含 32 種台灣特有種，含常見、紀錄與延伸參考物種，不全是台灣原生種
  圖鑑查詢不編造保育等級等精確資料，AI 整理會標明並建議查證
- 後端沒有即時搜尋能力，嚴謹版不宣稱已搜尋多個網站
- 不宣稱即時鳥況、多人即時共遊、碳排計算；觀察點不編造座標距離
- 鳥聲播放：8 種內建鳥（白頭翁、麻雀、黑冠麻鷺、五色鳥、大卷尾、珠頸斑鳩、夜鷺、小白鷺）用 Wikimedia Commons 自由授權錄音，後端截前 30 秒轉 m4a 快取，`/sound/<代號>.m4a` 供應，文字附錄製者、授權與來源頁，斯氏繡眼與紅嘴黑鵯查不到可確認錄音、誠實退回文字加網站連結，轉檔需 imageio-ffmpeg
- 鳥鳴目前不做自動辨識，語音只存聲景紀錄，這是後續擴充
- QR 只提供網站入口，不假裝已產生現場 QR Code
- 分析只依使用者自己的紀錄統計，沒有紀錄不編造數據
- 觀察紀錄先存在 Render 本機檔案，免費服務重啟或重新部署可能清空
  不是永久保存，CSV 匯出就是備份方式
- 尚未取得 LINE 認證帳號徽章

## 檔案

- app.py 後端主程式（只用 Python 標準函式庫，含 Flex 卡片與文字退回）
- config.py 網站連結與真實錨點集中設定
- messages.py 歡迎訊息、使用說明、關鍵字回覆（正式品牌語氣）
- knowledge.py 內建台灣常見鳥種、觀察點、尋寶任務、闖關題庫
- records.py 觀察紀錄、使用者狀態與 CSV 匯出
- richmenu.py 圖文選單定義，richmenu.json 是目前定義輸出
- assets/richmenu.png、assets/avatar.png、assets/banner.png
- tools/make_assets.py 產生三張素材圖（本機需要 Pillow）
- tools/create_richmenu.py 建立預設圖文選單，預設 dry-run
- tests/test_logic.py 本機測試，不需要金鑰

## 之後部署步驟（帳號已建立，後端尚未部署）

1. 建 GitHub 儲存庫，把這個資料夾推上去（不要把 .env 或 data/ 推上去）
2. 在 Render 建新的免費 Web Service，連到該儲存庫
   Build Command：pip install -r requirements.txt
   Start Command：python app.py
   或直接用 repo 裡的 render.yaml 建立
3. 本人親自把環境變數貼入 Render 後台，不要貼在聊天、截圖或文件
   - LINE_CHANNEL_ACCESS_TOKEN
   - LINE_CHANNEL_SECRET
   - GEMINI_API_KEY
   - GEMINI_MODEL 選填，預設 gemini-2.5-flash
   CSV 下載連結自動用 Render 的 RENDER_EXTERNAL_URL
4. LINE Developers 後台開啟 Messaging API，Webhook URL 填
   https://你的Render服務網址/webhook
   按 Verify 確認成功，並開啟 Use webhook
5. LINE 官方帳號後台關閉會與 Webhook 重複的自動回應
   以 Webhook 回覆為主，關鍵字自動回覆與 Webhook 二選一
   加入好友歡迎訊息由 Webhook 的 follow 事件回覆
6. 上傳大頭貼 assets/avatar.png 與背景圖 assets/banner.png，確認自我介紹與類別
7. 圖文選單：設好 LINE_CHANNEL_ACCESS_TOKEN 後執行
   python3 tools/create_richmenu.py --apply
   或在後台手動上傳 assets/richmenu.png 並照 richmenu.py 區域設定動作
8. 輕用量免費方案有訊息則數上限，展示前確認額度
   Render 免費服務閒置會休眠，第一次回覆可能要等喚醒

## 本機測試

python3 -m unittest discover -s tests -v

涵蓋真實錨點、關鍵字與歡迎訊息、無金鑰誠實退回、簽章驗證、
辨識後記錄、位置與語音聲景、手動記錄、取消、列紀錄、CSV 內容與 BOM、
圖鑑搜尋、AI 問答與嚴謹／閒聊模式切換不混線、核心指令優先、
地圖觀察點、鳥鳴、知識卡、任務完成、闖關流程、分析統計、QR、
Flex JSON 結構與文字退回、選單版面面積對齊、紀錄依 userId 隔離
