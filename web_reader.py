#!/usr/bin/env python3
"""
web_reader.py — 將網頁以 Safari 閱讀模式風格保存到本地

用法:
    python web_reader.py <URL> [-o 輸出目錄]

依賴安裝:
    pip install requests readability-lxml beautifulsoup4
    pip install playwright && playwright install chromium  # Twitter/X 等需 JS 的網站
"""

import argparse
import os
import re
import sys
from datetime import datetime
from urllib.parse import urlparse

try:
    import requests
    from readability import Document
    from bs4 import BeautifulSoup
except ImportError as e:
    print(f"缺少依賴: {e}")
    print("請執行: pip install requests readability-lxml beautifulsoup4")
    sys.exit(1)


# ── Safari 閱讀模式風格 CSS ──────────────────────────────────────────────────

READER_CSS = """\
*, *::before, *::after { box-sizing: border-box; }

html {
    height: 100%;
}

body {
    font-family: -apple-system, 'PingFang SC', 'Helvetica Neue', Georgia, serif;
    font-size: 18px;
    line-height: 1.75;
    color: #4f321c;
    background-color: #e0d8c8;
    margin: 0;
    padding: 22px 0 60px;
}

/* 白紙效果 */
#article {
    max-width: 720px;
    margin: 0 auto;
    padding: 53px 70px 60px;
    background-color: #f8f1e3;
    box-shadow: 0px 6px 16px 4px rgba(0, 0, 0, 0.18);
    min-height: 100%;
}

/* 文章標題與元資訊 */
.reader-title {
    font-size: 1.96em;
    font-weight: bold;
    line-height: 1.21;
    margin: 0 0 0.4em;
    color: #2c1a0e;
}

.reader-meta {
    font-size: 0.82em;
    color: rgba(79, 50, 28, 0.6);
    margin-bottom: 1.6em;
    border-bottom: 1px solid rgba(0, 0, 0, 0.12);
    padding-bottom: 0.8em;
}

.reader-meta a {
    color: inherit;
}

/* 正文標題 */
h1, h2, h3, h4, h5, h6 { font-weight: bold; }
h1 { font-size: 1.5em;  line-height: 1.4; }
h2 { font-size: 1.43em; }
h3 { font-size: 1.25em; }
h4, h5, h6 { font-size: 1em; margin: 1em 0; }

/* 段落與連結 */
p { margin: 0.85em 0; text-align: justify; }

a { color: #c08000; text-decoration: none; }
a:hover { text-decoration: underline; }

/* 引言 */
blockquote {
    border-left: 3px solid rgba(154, 128, 92, 0.35);
    margin-left: 2px;
    margin-right: 6px;
    padding-left: 16px;
    color: rgba(79, 50, 28, 0.85);
}

/* 行內代碼與代碼塊 */
code {
    font-family: 'Menlo', 'Courier New', monospace;
    font-size: 0.87em;
    background: rgba(0, 0, 0, 0.06);
    padding: 1px 4px;
    border-radius: 3px;
}

pre {
    font-family: 'Menlo', 'Courier New', monospace;
    font-size: 0.87em;
    line-height: 1.45;
    background: rgba(0, 0, 0, 0.05);
    padding: 12px 16px;
    border-radius: 4px;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-all;
}

pre code {
    background: none;
    padding: 0;
    font-size: inherit;
}

/* 圖片 — 核心修復：防止圖片溢出容器 */
#article img {
    /* By default, images are centered on their own line. */
    margin: auto;
    display: block;
    height: auto;
    max-width: 100% !important;
    margin-inline-start: 0px !important;
}

/* 小型行內圖標（認證徽章、表情符號圖片等，≤ 64px）：保持行內顯示，不縮放。*/
#article img.reader-image-tiny {
    display: inline;
    margin: 0;
    max-width: none !important;
    margin-inline-start: unset !important;
    vertical-align: middle;
}

/* 圖表說明 */
figure {
    margin: 1.4em 0;
}

figcaption {
    font-size: 0.78em;
    color: rgba(79, 50, 28, 0.75);
    margin-top: 0.6em;
    text-align: center;
    font-style: italic;
}

/* 表格 */
table {
    border-collapse: collapse;
    font-size: 0.9em;
    width: 100%;
    margin: 1em 0;
}
td, th {
    border: 1px solid #d0bf9e;
    padding: 0.25em 0.5em;
}
th {
    background: rgba(154, 128, 92, 0.08);
}

/* 分隔線 */
hr {
    border: none;
    height: 1px;
    background: rgba(0, 0, 0, 0.15);
    margin: 2em 0;
}

/* 列表 */
ul, ol { padding-left: 1.8em; }
li { margin: 0.3em 0; }

/* 上下標 */
sup, sub { font-size: 0.75em; line-height: 1; }

/* 推文容器 */
.tweet {
    border-left: 3px solid rgba(154, 128, 92, 0.4);
    padding-left: 14px;
    margin: 1.2em 0;
}

.tweet-text {
    margin-bottom: 0.6em;
}

.tweet-text a {
    word-break: break-all;
}

/* 小屏幕適配 */
@media (max-width: 760px) {
    body { padding: 0; }
    #article {
        padding: 32px 24px 48px;
        box-shadow: none;
    }
    .reader-title { font-size: 1.5em; }
}
"""


# ── 工具函數 ─────────────────────────────────────────────────────────────────

def sanitize_filename(name: str, max_len: int = 80) -> str:
    """將標題轉換為安全的文件名。"""
    name = re.sub(r'[\\/*?:"<>|\n\r\t]', '', name)
    name = name.strip().replace(' ', '_')
    return name[:max_len] if name else 'article'


def is_js_required(url: str) -> bool:
    """判斷是否需要 JavaScript 渲染（如 Twitter/X）。"""
    js_sites = ['twitter.com', 'x.com']
    host = urlparse(url).hostname or ''
    return any(host == s or host.endswith('.' + s) for s in js_sites)


def fetch_page(url: str) -> tuple[str, str]:
    """抓取網頁 HTML，返回 (html文本, 最終URL)。"""
    headers = {
        'User-Agent': (
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
            'AppleWebKit/605.1.15 (KHTML, like Gecko) '
            'Version/17.4 Safari/605.1.15'
        ),
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    }
    resp = requests.get(url, headers=headers, timeout=30, allow_redirects=True)
    resp.raise_for_status()
    # 優先使用服務器聲明的編碼，否則自動檢測
    if resp.encoding and resp.encoding.lower() not in ('iso-8859-1', 'latin-1'):
        encoding = resp.encoding
    else:
        encoding = resp.apparent_encoding or 'utf-8'
    html = resp.content.decode(encoding, errors='replace')
    return html, resp.url


def fetch_page_js(url: str) -> tuple[str, str]:
    """使用 Playwright 抓取需要 JavaScript 渲染的頁面（如 Twitter/X）。"""
    try:
        from playwright.sync_api import (
            sync_playwright,
            TimeoutError as PlaywrightTimeout,
        )
    except ImportError:
        print("錯誤：抓取 Twitter/X 需要 Playwright。", file=sys.stderr)
        print("請執行：", file=sys.stderr)
        print("  pip install playwright", file=sys.stderr)
        print("  playwright install chromium", file=sys.stderr)
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/120.0.0.0 Safari/537.36'
            ),
            locale='zh-TW',
            viewport={'width': 1280, 'height': 900},
        )
        page = context.new_page()
        try:
            page.goto(url, wait_until='domcontentloaded', timeout=30000)
            # 等待 Twitter 主要內容節點出現
            try:
                page.wait_for_selector(
                    'article, [data-testid="tweetText"], [data-testid="article"]',
                    timeout=15000,
                )
            except PlaywrightTimeout:
                pass  # 逾時後仍嘗試解析已載入內容
            # 額外等待動態內容
            page.wait_for_timeout(2000)
        except PlaywrightTimeout:
            pass

        html = page.content()
        final_url = page.url
        browser.close()

    return html, final_url



def extract_twitter_content(html: str, url: str) -> tuple[str, str]:
    """
    專門解析 Twitter/X 頁面（推文、長文 / Notes）。
    保留圖片與超連結。返回 (title, html_content)。
    """
    soup = BeautifulSoup(html, 'html.parser')

    # ── 取標題：依序嘗試 og:title、og:description、<title> ──
    title = ''
    for meta_attr, meta_key in [('property', 'og:title'), ('name', 'og:title'),
                                  ('property', 'og:description')]:
        tag = soup.find('meta', attrs={meta_attr: meta_key})
        if tag and tag.get('content', '').strip():
            title = tag['content'].strip()
            break
    if not title:
        t = soup.find('title')
        if t:
            # Twitter 的 <title> 通常是 "使用者 on X: ..." 格式
            title = t.get_text(strip=True)
            title = re.sub(r'\s+on\s+X\s*:', ':', title)
            title = re.sub(r'\s+on\s+Twitter\s*:', ':', title)

    # ── 文字提取（與圖片分開，避免圖片的存在擋掉 fallback）──
    text_parts: list[str] = []

    # Twitter Notes / Articles（長文）— article 節點含完整文字與連結
    article_node = soup.find(attrs={'data-testid': 'article'})
    if article_node:
        text_parts.append(str(article_node))

    # 一般推文文字（含超連結、hashtag、mention）
    if not text_parts:
        for node in soup.find_all(attrs={'data-testid': 'tweetText'}):
            text_parts.append(f'<div class="tweet-text">{node.decode_contents()}</div>')

    # Fallback：readability（僅在完全找不到文字時觸發，不受圖片影響）
    if not text_parts:
        doc = Document(html, url=url)
        if not title:
            title = doc.short_title() or doc.title() or 'Untitled'
        text_parts.append(doc.summary(html_partial=True))

    # ── 圖片提取（全局搜索，獨立於文字路徑之外，總是執行）──
    media_parts: list[str] = []

    for photo_div in soup.find_all(attrs={'data-testid': 'tweetPhoto'}):
        img = photo_div.find('img')
        if img and img.get('src'):
            alt = img.get('alt', '').replace('"', '&quot;')
            media_parts.append(f'<figure><img src="{img["src"]}" alt="{alt}"></figure>')

    seen_posters: set[str] = set()
    for video in soup.find_all('video'):
        poster = video.get('poster', '').strip()
        if poster and poster not in seen_posters:
            seen_posters.add(poster)
            media_parts.append(
                f'<figure><img src="{poster}" alt="video thumbnail"></figure>'
            )

    return title or 'Untitled', '\n'.join(text_parts + media_parts)


def extract_content(html: str, url: str) -> tuple[str, str]:
    """使用 readability 提取正文（模擬 Safari 閱讀模式）。"""
    doc = Document(html, url=url)
    title = doc.short_title() or doc.title() or 'Untitled'
    # html_partial=True 只返回 <body> 內容片段
    content = doc.summary(html_partial=True)
    return title.strip(), content


_TINY_THRESHOLD = 64  # px，小於等於此值視為行內小圖標


def _is_tiny_image(img) -> bool:
    """
    判斷圖片是否為小型行內圖標（如認證徽章）。
    server-side 沒有 naturalWidth，依賴 HTML 的 width/height 屬性。
    兩個維度都不超過閾值才認定為小圖標。
    """
    try:
        w = int(img.get('width', 0) or 0)
        h = int(img.get('height', 0) or 0)
    except (ValueError, TypeError):
        return False
    if w > 0 and h > 0:
        return w <= _TINY_THRESHOLD and h <= _TINY_THRESHOLD
    if w > 0:
        return w <= _TINY_THRESHOLD
    if h > 0:
        return h <= _TINY_THRESHOLD
    return False


def fix_images(soup: BeautifulSoup) -> None:
    """
    區分小型行內圖標與正文圖片，分別處理：
    - 小圖標（≤ 64px）：標記 reader-image-tiny 類，保留行內顯示與原始尺寸。
    - 正文圖片：移除硬編碼的 width / margin-inline-start，讓 CSS max-width:100% 生效。
    （對應文章"調整圖片宽度"一節的修復。）
    """
    for img in soup.find_all('img'):
        if _is_tiny_image(img):
            # 小圖標：打上標記類，CSS 排除縮放規則，不改變其尺寸屬性
            existing = img.get('class', [])
            if isinstance(existing, str):
                existing = existing.split()
            if 'reader-image-tiny' not in existing:
                img['class'] = [*existing, 'reader-image-tiny']
            continue

        # 正文圖片：清除 style 中的 width 和 margin-inline-start
        style = img.get('style', '')
        style = re.sub(r'width\s*:[^;]+;?\s*', '', style)
        style = re.sub(r'margin-inline-start\s*:[^;]+;?\s*', '', style)
        style = style.strip().rstrip(';')
        if style:
            img['style'] = style
        elif 'style' in img.attrs:
            del img['style']

        # 移除 HTML 屬性中的固定寬高
        for attr in ('width', 'height'):
            if attr in img.attrs:
                del img[attr]


def build_html(title: str, content: str, source_url: str) -> str:
    """組裝完整的閱讀模式 HTML 頁面。"""
    soup = BeautifulSoup(content, 'html.parser')
    fix_images(soup)

    date_str = datetime.now().strftime('%Y-%m-%d')
    escaped_title = (
        title.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    )
    escaped_url = source_url.replace('"', '%22')

    return f"""<!DOCTYPE html>
<html lang="zh-Hans">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="source-url" content="{escaped_url}">
  <meta name="saved-date" content="{date_str}">
  <title>{escaped_title}</title>
  <style>
{READER_CSS}
  </style>
</head>
<body>
  <div id="article">
    <h1 class="reader-title">{escaped_title}</h1>
    <div class="reader-meta">
      來源：<a href="{escaped_url}">{source_url}</a>&ensp;·&ensp;保存於 {date_str}
    </div>
    {soup}
  </div>
</body>
</html>"""


# ── 主程序 ───────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        prog='web_reader',
        description='將網頁以 Safari 閱讀模式風格保存到本地 HTML 文件。',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python web_reader.py https://example.com/article
  python web_reader.py https://example.com/article -o ~/Documents/saved
        """,
    )
    parser.add_argument('url', help='要保存的網頁 URL')
    parser.add_argument(
        '-o', '--output',
        default='.',
        metavar='DIR',
        help='輸出目錄（默認：當前目錄）',
    )
    args = parser.parse_args()

    # 1. 抓取頁面
    print(f"正在抓取: {args.url}")
    use_js = is_js_required(args.url)
    try:
        if use_js:
            print("偵測到 Twitter/X，使用 JavaScript 渲染模式…")
            html_raw, final_url = fetch_page_js(args.url)
        else:
            html_raw, final_url = fetch_page(args.url)
    except requests.RequestException as e:
        print(f"錯誤：無法抓取頁面 — {e}", file=sys.stderr)
        sys.exit(1)

    # 2. 提取正文
    print("正在提取正文（閱讀模式）…")
    if use_js:
        title, content = extract_twitter_content(html_raw, final_url)
    else:
        title, content = extract_content(html_raw, final_url)
    print(f"標題: {title}")

    # 3. 組裝閱讀模式 HTML
    print("正在生成閱讀模式頁面…")
    output_html = build_html(title, content, final_url)

    # 4. 確定輸出文件路徑
    os.makedirs(args.output, exist_ok=True)
    date_prefix = datetime.now().strftime('%Y%m%d')
    safe_title = sanitize_filename(title)
    filename = f"{date_prefix}_{safe_title}.html"
    filepath = os.path.join(args.output, filename)

    # 如果文件名已存在，附加序號
    if os.path.exists(filepath):
        base = f"{date_prefix}_{safe_title}"
        n = 2
        while os.path.exists(os.path.join(args.output, f"{base}_{n}.html")):
            n += 1
        filepath = os.path.join(args.output, f"{base}_{n}.html")

    # 5. 寫入文件
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(output_html)

    print(f"已保存: {filepath}")


if __name__ == '__main__':
    main()
