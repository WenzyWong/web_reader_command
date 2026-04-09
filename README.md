# Web reader - command line tool

將網頁以 Safari 閱讀模式風格保存為本地 HTML 文件，去除廣告等無關信息。

啟發自[《一种将线上内容精简格式后保存到本地的方法》](https://utgd.net/article/8492)，將文章的手動操作內容改為自動化流程。幾處改動包括：

1. 移除了轉換為 PDF 形式（個人非常不喜歡使用 PDF 閱讀）；
2. 在存儲靜態網頁的基礎上增加了對需要 JavaScript 渲染頁面的支持。

本地化主要是為了：

1. 避免發文者帳號異常或文章刪除導致無法檢視想讀的信息；
2. 避免自己🪜不穩定導致無法閱讀一些牆外平台的文章；
3. 喜歡在網頁端讀文獻而不喜歡使用 PDF，使用本地化網頁對我眼睛很友好，還可以免於反覆登錄學校帳號。

還有一個同功能的 chrome 插件見 [WenzyWong/web_reader_extension](https://github.com/WenzyWong/web_reader_extension)。

---

## 安裝

```bash
git clone git@github.com:WenzyWong/web_reader_command.git
cd web_reader_command
bash install.sh
```

此命令會自動安裝所有依賴。

---

## 用法

```bash
python web_reader.py <URL> [-o 輸出目錄]
```

**示例：**

```bash
# 保存到當前目錄
python web_reader.py https://example.com/article

# 指定輸出目錄
python web_reader.py https://example.com/article -o ~/Documents/saved_pages

```

輸出文件以 `YYYYMMDD_標題.html` 格式命名，可直接在瀏覽器中打開閱讀。

---

## 功能

- **閱讀模式排版**：仿 Safari 閱讀模式，去除廣告與導航欄，保留正文、圖片、超連結
- **Twitter/X 支持**：自動偵測 Twitter/X 網址，啟用 JavaScript 渲染模式，保留推文文字、圖片、影片封面
- **編碼自動檢測**：正確處理中文等多語言頁面
- **防重複命名**：輸出文件名衝突時自動附加序號

---

## 文件說明

| 文件 | 說明 |
|------|------|
| `web_reader.py` | 主腳本 |
| `requirements.txt` | Python 依賴清單 |
| `install.sh` | 一鍵安裝腳本 |

---

## 依賴

| 套件 | 用途 |
|------|------|
| requests | 抓取靜態網頁 |
| readability-lxml | 提取正文（閱讀模式） |
| beautifulsoup4 | HTML 解析與處理 |
| playwright + Chromium | JavaScript 渲染（Twitter/X） |
