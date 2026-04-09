#!/bin/bash
# web_reader 依賴安裝腳本
set -e
pip install -r "$(dirname "$0")/requirements.txt" && playwright install chromium
echo "安裝完成，可執行：python web_reader.py <URL> -o <輸出目錄>"
