# -*- coding: utf-8 -*-
# ============================================================
# Colab 可直接執行：SPDR + Tema + VanEck + iShares + Roundhill ETF 每日快照 + 任兩日比較（v3.8.58 新增 SPDR XLC）
# 需求：
# 1) 每日分開儲存 {SNAPSHOT_PREFIX}_holdings_<holding_asof>.csv / {SNAPSHOT_PREFIX}_meta_<meta_asof>.csv
# 2) 檔名日期自動使用資料內部 as-of；不再建立會混淆的 meta alias
# 3) 報告只看 ETF 股數變化 + 持股變化，不做 watch list
# 4) Widget 輸入「今日快照日期」「比較快照日期」後產生比較報告
# 5) Fund Top Holdings as of <date> https://www.ssga.com/us/en/intermediary/etfs/state-street-technology-select-sector-spdr-etf-xlk
# 6) 比較報告「槓桿ETF」分頁：合併 TradR、Direxion、Roundhill MAGX、REX / T-REX 與 GraniteShares 官方全槓桿 ETF，格式參照「ETF股數變化」，新增最新 Premium/Discount。
# v3.8.11 最小改動：新增 XLI / XLV / XLP / XLF / XLY（SPDR/SSGA）與 IWM（iShares）；ARTY 已存在並保留。
# Roundhill holdings 由 DailyNAV Rate Date 起往前回溯 15 日找可用 CSV；其餘沿用 v3.8.11。
# v3.8.12 最小改動：每日另抓 TradR 官方 ETF 全清單與最新 NAV/AUM/股數/Premium-Discount，兩日報告新增「槓桿ETF」分頁。
# v3.8.13 最小改動：同一「槓桿ETF」分頁加入 Direxion all-etfs 官方頁面中 Daily Target 為 ±100%/±200%/±300% 的槓桿與反向 ETF。
# v3.8.14 最小修正：Direxion HTML 遇 403 時改用官方 ETFs List PDF 動態解析；個別產品頁可用 Jina Reader 備援。
# v3.8.14 最小修正：Roundhill holdings 從 DailyNAV Rate Date 起回溯，拒絕週末／晚於 Rate Date 的錯誤 as-of。
# v3.8.15 最小修正：Direxion 完全移除 Yahoo / yfinance 備援，只接受 Direxion 官方 all-etfs、官方 PDF、官方產品頁資料；官方未揭露的 AUM／Shares Outstanding 保留空值。
# v3.8.18 最小改動：Direxion 只抓取指定 64 檔，並直接使用固定的 Direxion 官方產品頁 URL；不再依賴 all-etfs／PDF 產生 product_url。
# v3.8.19 最小修正：Colab requests／Jina 對 Direxion 固定產品頁仍回 403，改用單一 Headless Chromium 直接開啟 40 個官方產品頁；HTTP/Jina 僅作瀏覽器失敗後的官方備援。
# v3.8.20 最小修正：Chromedriver 在 Colab 啟動失敗，Direxion 改以 curl_cffi 模擬 Chrome TLS/HTTP 指紋直接讀取固定官方產品頁；僅剩餘失敗頁才以 Selenium Manager／webdriver-manager 瀏覽器備援。
# v3.8.21 最小改動：Direxion 的 NAV／Market Price／Premium-Discount 仍只取官網；AUM／Shares Outstanding 官網缺值時才以 Yahoo Finance 補值，並優先用官網 NAV 與 Yahoo AUM／股數互相反推缺少欄位。
# v3.8.22 最小改動：Direxion 完全停止使用 Yahoo 備援；改讀 https://www.direxion.com/holdings/<ticker>.csv，優先解析 CSV 內直接值，否則由 Market Value／% of Net Assets 推算 AUM，再以官方 NAV 反推 Shares Outstanding。
# v3.8.23 最小改動：TradR 完全移除 Yahoo／yfinance 備援；NAV、AUM、股數與 Premium/Discount 僅接受 TradR／FilePoint 官方來源，官方暫時無法解析時保留空值與錯誤說明。
# v3.8.24 最小改動：TradR 改由 https://www.tradretfs.com/<ticker> 商品頁取得 As of、NAV、Closing Price、Premium/Discount、AUM 與 Shares Outstanding；先解析商品頁官方 NAV iframe，缺值時以單一 Headless Chromium 讀取商品頁內已渲染資料，不使用 Yahoo 備援。
# v3.8.25 最小修正：TradR 不再使用 Selenium／ChromeDriver；HTTP iframe 為 TBD 時改由 Playwright 直接控制 Colab Chromium，先開商品頁再讀取其 FilePoint 官方 NAV iframe，避免 ChromeDriver session not created。
# v3.8.26 最小修正：TradR Playwright 固定使用 bundled Chromium，首次啟動自動執行 playwright install --with-deps chromium，補齊 Colab 缺少的 libatk 等系統函式庫；不再誤用 /usr/bin/chromium-browser Snap 包裝器。
# v3.8.27 最小修正：TradR Playwright 進度改為每檔完成後才顯示成功數，並在結束時明確列出仍缺欄位的 ticker，避免將「74/74，成功 73」誤判為有一檔失敗。
# v3.8.28 最小修正：TradR 不再以頁面數字總數判定完成；改用實際解析 complete_ok 等待 AUM／Shares Outstanding，並對仍缺欄位 ETF 進行最多 3 輪重試。
# v3.8.31 最小改動：槓桿 ETF 僅讀寫 leveraged_etf_meta_<DATE>.csv；完全移除分開快照的保存與歷史相容讀取，啟動時刪除既有分開 CSV。
# v3.8.32 最小改動：Direxion 的 NAV 與 AUM 改採 Yahoo Finance；官方產品頁仍提供基金名稱、Daily Target、Market Price 與 Premium/Discount，官方 holdings CSV 僅提供 Shares Outstanding。
# v3.8.33 最小改動：Direxion 的 NAV、Market Price、Premium/Discount 全部使用 Yahoo；Shares Outstanding 僅取官方 holdings CSV，並嚴格比對 Yahoo 日期與 holdings as-of；AUM = NAV × Shares Outstanding。
# v3.8.34 最小修正：Direxion holdings CSV 內容沒有 as-of 時，改讀官方 CSV HTTP Last-Modified，轉成美東日期後再與 Yahoo meta_asof 嚴格比對；不放寬日期驗證。
# v3.8.35 最小修正：Direxion holdings CSV 日期只接受 TradeDate 欄位；必須與 Yahoo NAV／Market Price／Premium-Discount 的 meta_asof 完全同日，才採用 Shares Outstanding 並計算 AUM = NAV × Shares Outstanding；完全移除 HTTP Last-Modified 日期備援。
# v3.8.36 最小修正：Roundhill holdings 改從美東今日依官網檔名規則往前回溯；holding_asof 直接採 CSV 內 Date／As Of Date，不再固定減 1 天。只接受不晚於 DailyNAV Rate Date 的交易日；新版 20260724 CSV 因此會正確保存為 20260724。
# v3.8.37 最小改動：Direxion NAV、Market Price、Premium/Discount 恢復只取官方產品頁；產品頁 As of 必須與本次快照日期相同才記錄價格、股數與 AUM。Shares Outstanding 只取官方 holdings CSV，CSV TradeDate 僅供檢視、不參與日期驗證；AUM = 官方 NAV × 官方 Shares Outstanding。
# v3.8.38 最小修正：Direxion 官方頁日期解析改回 v3.8.31 的嚴格定位方式；只接受「NAV and Market Price information as of」或該 ticker 的「NAV (Net Asset Value) ... As of」日期，不再使用過寬的任意 As of，避免誤抓 June 30 績效基準日期。
# v3.8.39 最小改動：合併槓桿 ETF 快照與「槓桿ETF」分頁新增 Roundhill MAGX / RAM；MAGX 使用 Roundhill 官方 DailyNAV CSV。
# v3.8.40 最小修正：RAM 不存在於 Roundhill DailyNAV CSV；改讀 REX Shares / T-REX 官方 RAM 商品頁的 As of、NAV、Closing Price、Discount/Premium、Fund Assets 與 Shares Outstanding。
# v3.8.41 最小改動：新增 REX / T-REX 官方目前全部槓桿與反向 ETF；產品清單優先由官方 T-REX 頁面動態解析，逐檔只讀 REX 官方商品頁。RAM 移入共用 REX 流程，Roundhill 指定槓桿清單只保留 MAGX。
# v3.8.42 最小修正：REX 官方商品頁遇 HTTP 429 時加入全域節流、Retry-After／指數退避、curl_cffi Chrome 指紋備援，並在首輪後僅對失敗 ETF 逐檔重試，避免清單尾端商品因請求過快缺值。
# v3.8.43 最小改動：新增 GraniteShares 官方 Leveraged 頁面目前全部槓桿／反向 ETF；清單動態解析並排除 Fund Delisting。
# v3.8.44 最小修正：GraniteShares 商品頁在 Colab Headless Chromium 顯示 --，改以商品頁官方 holdings XLS 取得 Position Date、NAV/Share、Shares Outstanding，AUM = NAV × Shares Outstanding；Closing Price 優先取官方頁渲染值，缺值時才用 Yahoo 同日未調整收盤價補值並計算 Premium/Discount。LCDL 以官方 Fund Delisting 標記及固定排除集合雙重過濾。
# v3.8.45 最小修正：GraniteShares holdings 檔名日期才是 NAV/Share 所屬交易日；檔內 Position Date 是下一交易日持倉日期。meta_asof、Yahoo Closing Price 與 Premium/Discount 全部改用 holdings 檔名日期嚴格對齊，Position Date 僅保留供檢視，避免整批一天錯位與假性大幅折溢價。
# v3.8.46 最小改動：新增 Roundhill Photonics & Optics ETF（LYTE）；加入預設/完整清單、Roundhill 官方來源映射與主動式 ETF 標示。
# v3.8.47 最小改動：Roundhill 若週六／週日才發布最新 holdings/meta，使用該週末最新官方數值，但 effective as-of 映射到前一個週五；官方原始週末日期另保留供稽核。
# v3.8.48 最小修正：Roundhill holdings 改以「檔名/發布日期」判斷週末更新。若週六/週日檔案內部 Date 已是下一交易日（例如 8/9 檔內 Date=8/10），仍採用該週末最新檔案內容並歸檔至前一週五。
# v3.8.49 最小修正：Roundhill 檔名日期不再視為真正發布日；新增 HTTP Last-Modified / ETag 與較新候選檔失敗原因。若 08062026.csv 在週末被原地覆寫，可直接辨識實際更新時間；同時清楚顯示 0810/0809/0808/0807 為何未採用。
# v3.8.50 最小修正：Roundhill 實際出現「Holdings_08072026.csv 但 CSV Date=08/10/2026」；當 DailyNAV Rate Date 為週五、檔名日期正好等於該週五、CSV Date 正好是下一個平日（通常週一）時，採用該較新檔案內容，但 effective holding_asof 映射回週五，避免退回舊的 Holdings_08062026.csv。
# v3.8.51 最小修正：Roundhill holdings 的 CSV Date / As Of Date 為實際持倉日期，優先於檔名日期與 DailyNAV Rate Date。若 Friday 檔名內 Date 已是下一個平日（例如 08072026.csv 內 Date=08/10/2026），直接保存 holding_asof=2026/08/10，不再映射回 Friday；DailyNAV/meta 仍各自依自己的 Rate Date 保存。
# v3.8.53 最小修正：進一步分離 Roundhill「實際持倉日期」與「來源檔名鍵日期」。holding_asof / roundhill_official_holding_asof 一律以 CSV Date / As Of Date 為準；新增 roundhill_source_filename_date 僅供稽核，舊 roundhill_holdings_filename_date / roundhill_holdings_file_date 保留相容。比較與快照檔名不使用來源檔名鍵日期。
# v3.8.54 最小改動：新增 iShares MSCI Taiwan ETF（EWT）；納入預設與完整 ETF 清單，沿用 iShares 官方 fundDownload / AJAX holdings、產品頁 meta 與現有快照和兩日比較機制。
# v3.8.55：新增 iShares MSCI Japan ETF（EWJ）與 iShares MSCI South Korea ETF（EWY）；沿用 EWT 的官方 holdings / meta / 快照 / 比較機制。
# v3.8.56 最小改動：新增 State Street SPDR Dow Jones Industrial Average ETF Trust（DIA）；納入預設與完整清單，沿用 SSGA 官方每日 holdings XLSX、fund page meta、快照和兩日比較機制。
# v3.8.57 最小改動：新增 XLU（公用事業）、XLB（原物料）、XLRE（房地產）；納入預設與完整清單，沿用 SSGA 官方每日 holdings XLSX、fund page meta、快照和兩日比較機制。
# v3.8.58 最小改動：新增 XLC（通信服務）；納入預設與完整清單，沿用 SSGA 官方每日 holdings XLSX、fund page meta、快照和兩日比較機制；至此涵蓋 S&P 500 全部 11 大產業 Select Sector SPDR ETF。
# iShares 官網 Net Assets of Fund 若採 K/M/B 縮寫（如 $18,210 M），換算為完整 USD 金額。
# ============================================================

import sys, subprocess, importlib.util, os, re, io, json, time, warnings, csv, shutil, html as html_lib, random, threading
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urljoin
from email.utils import parsedate_to_datetime

# ----------------------------
import pandas as pd
import requests
from bs4 import BeautifulSoup
from dateutil import parser as dtparser
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from pypdf import PdfReader

warnings.filterwarnings("ignore")

# ============================================================
# 1. 使用者設定區
# ============================================================

TZ = ZoneInfo("Asia/Taipei")
TODAY = datetime.now(TZ).date()

# 預設追蹤清單：以「科技/AI/軟體/半導體 + AI電力/能源」為主，避免一次抓太多造成 Colab 等待過久。
# 若想全抓，Widget ETF清單可改成 ALL_RELATED_ETF_TICKERS。
DEFAULT_ETF_TICKERS = "DIA,XLK,XLI,XLV,XLP,XLF,XLY,XLU,XLB,XLRE,XLC,XSD,XNTK,XSW,XITK,DISK,LAZR,VOLT,NASA,SMH,SMHX,SOXX,IYW,IGV,IGM,IWM,EWT,EWJ,EWY,ARTY,BAI,IDEF,IETC,DRAM,LYTE,CHAT,MAGS,IDGT,ICLN,XLE,XOP,IXC,IYE,POWR,CIBR,HACK,BUG,IYC,IYF,IYG,IYH,IYJ,IYK,IYM,IYR,IYT,IYY,IYZ,IXG,IXJ,IXN,IXP,GLD,XBI,BOTZ,PPA"

# 目前程式已設定來源的相關 ETF 總表。
# 分類：
# - SPDR/SSGA：道瓊工業平均指數、科技、工業、醫療、必需消費、金融、非必需消費、公用事業、原物料、房地產、通信服務、半導體、軟體、能源、油氣、清潔能源
# - Tema：AI 記憶體、光子/光通訊、電氣化/AI電力
# - VanEck：半導體、無晶圓廠半導體、電競軟體/硬體、數位轉型、天然資源、核能/低碳/能源基礎建設
# - iShares：台灣、日本、韓國股票、美國小型股、科技、軟體、AI、數位基礎建設、半導體、清潔能源、傳統能源、電力基礎建設、鋰電/儲能材料
ALL_RELATED_ETF_TICKERS = ",".join([
    "DIA", "XLK", "XLI", "XLV", "XLP", "XLF", "XLY", "XLU", "XLB", "XLRE", "XLC", "XSD", "XSW", "XNTK", "XITK", "XLE", "XOP", "XES", "CNRG",
    "DISK", "LAZR", "VOLT", "NASA",
    "DRAM", "LYTE", "CHAT", "MAGS", "METV", "NERD", "HUMN",
    "SMH", "SMHX", "ESPO", "DAPP", "HAP", "NLR", "EINC", "SMOG",
    "SOXX", "IYW", "IGV", "IGM", "IXN", "IWM", "EWT", "EWJ", "EWY", "ARTY", "BAI", "IDEF", "IETC", "XT", "IDGT", "IDRV", "IBLC",
    "ICLN", "IXC", "IYE", "IEO", "IEZ", "IGE", "POWR", "ETEC", "ILIT",
    "CIBR", "HACK", "BUG",
    "IYC", "IYF", "IYG", "IYH", "IYJ", "IYK", "IYM", "IYR", "IYT", "IYY", "IYZ", "IXG", "IXJ", "IXP",
])

# v3.8.12：TradR 官方槓桿 ETF 全產品清單與每日快照。
# 清單每次由官方 /etfs 頁面動態讀取；fallback 僅在官方表格暫時無法解析時使用。
TRADR_PRODUCT_LIST_URL = "https://www.tradretfs.com/etfs"
TRADR_NAV_URL_TEMPLATE = "https://axsetf.filepoint.live/v2/{ticker}/nav"
TRADR_PRODUCT_URL_TEMPLATE = "https://www.tradretfs.com/{ticker}"
# TradR 抓取並行數；資料只會寫入合併快照。
TRADR_MAX_WORKERS = 8

# v3.8.25：TradR 仍由每檔 https://www.tradretfs.com/<ticker> 商品頁取得資料。
# requests 先讀商品頁內官方 NAV iframe；如果 iframe 尚未渲染或仍是 TBD，
# 改由 Playwright 直接控制同一個 Colab Chromium，完全不依賴 ChromeDriver。
TRADR_USE_PRODUCT_PAGE_PLAYWRIGHT = True
TRADR_PLAYWRIGHT_PAGE_LOAD_TIMEOUT_MS = 45_000
TRADR_PLAYWRIGHT_WAIT_TIMEOUT_MS = 18_000
TRADR_PLAYWRIGHT_FIELD_WAIT_TIMEOUT_MS = 22_000
TRADR_PLAYWRIGHT_MAX_PASSES = 3
TRADR_PLAYWRIGHT_RETRY_DELAY = 0.80
TRADR_PLAYWRIGHT_REQUEST_DELAY = 0.10
TRADR_PLAYWRIGHT_SHOW_PROGRESS = True
TRADR_PLAYWRIGHT_INSTALL_BUNDLED_CHROMIUM_FALLBACK = True
TRADR_PLAYWRIGHT_INSTALL_WITH_DEPS = True

# v3.8.18：Direxion 官方科技類槓桿／反向 ETF（指定清單）。
# #fundTypes=leveraged 是瀏覽器端 fragment，requests 不會送到伺服器，因此仍需依 Daily Target 篩選。
# Direxion 本版不再依賴 all-etfs／官方 PDF 產生 product_url；
# 直接使用 DIREXION_SELECTED_PRODUCT_URLS 內建的 40 個官方產品頁，覆蓋指定 64 檔 ETF。
# 個別產品頁由單一 Headless Chromium 直接開啟；requests／Jina 只在瀏覽器個別頁面失敗時作官方備援。
# Direxion 官方產品頁提供基金名稱、Daily Target、NAV、Market Price、Premium/Discount 與 As of。
# 官方產品頁日期必須等於本次快照日期；官方 Daily Fund Holdings CSV 僅取得 Shares Outstanding。
# CSV TradeDate 不作日期檢查，AUM = 官方 NAV × 官方 Shares Outstanding。
DIREXION_PRODUCT_LIST_URL = "https://www.direxion.com/all-etfs/#fundTypes=leveraged"
DIREXION_PRODUCT_LIST_FETCH_URL = "https://www.direxion.com/all-etfs"
DIREXION_PRODUCT_LIST_FETCH_URLS = [
    "https://www.direxion.com/all-etfs?keyword=wfh+etf",
    "https://www.direxion.com/all-etfs?filter=sector-equity",
    "https://www.direxion.com/all-etfs",
    "https://www.direxion.com/all-etfs/",
]
DIREXION_OFFICIAL_LIST_PDF_URLS = [
    "https://www.direxion.com/uploads/Direxion-ETFs-List.pdf",
    "https://www.direxion.com/uploads/All-ETFs-List-1.pdf",
]
DIREXION_JINA_READER_PREFIX = "https://r.jina.ai/http://"
DIREXION_USE_JINA_READER_FALLBACK = True
DIREXION_USE_OFFICIAL_PDF_FALLBACK = True
# v3.8.31：所有發行商共用的唯一槓桿 ETF 快照檔名。
LEVERAGED_SNAPSHOT_PREFIX = "leveraged_etf_meta"
DIREXION_MAX_WORKERS = 8

# v3.8.41：Roundhill 自有 DailyNAV 槓桿 ETF 指定清單。
# RAM / RAMZ 與其他 T-REX 商品改由下方 REX 官方動態清單統一處理，避免重複列入。
ROUNDHILL_LEVERAGED_PRODUCTS = {
    "MAGX": {
        "fund_name": "Roundhill Daily 2X Long Magnificent Seven ETF",
        "reference_security": "MAGS",
        "target": "2X",
        "exposure": "Long",
        "reset_period": "Daily",
        "inception_date": "02/29/2024",
        "options_available": "Yes",
        "product_url": "https://www.roundhillinvestments.com/etf/magx/",
    },
}
ROUNDHILL_LEVERAGED_ETFS = list(ROUNDHILL_LEVERAGED_PRODUCTS)

# v3.8.41：REX Shares / T-REX 官方全部槓桿與反向 ETF。
# 每次執行先從官方 T-REX 清單頁動態解析「TICKER | ±2X Daily UNDERLYING」連結，
# 因此官方新增或移除商品時，不必手動修改主清單。
# 只有清單頁暫時無法解析時才使用 2026-07-31 的官方頁備援名單。
REX_LEVERAGED_PRODUCT_LIST_URL = "https://www.rexshares.com/t-rex-leveraged-etfs/"
REX_PRODUCT_URL_TEMPLATE = "https://www.rexshares.com/{ticker}/"
# v3.8.42：REX 官網會對短時間大量並行請求回覆 HTTP 429。
# 因此降低首輪並行數，並以全域間隔控制所有 REX 請求的起始時間。
REX_MAX_WORKERS = 3
REX_PRODUCT_PAGE_TIMEOUT = 45
REX_PRODUCT_PAGE_RETRIES = 3
REX_SHOW_PROGRESS = True
REX_DYNAMIC_LIST_MIN_COUNT = 20
REX_REQUEST_MIN_INTERVAL = 0.90
REX_RATE_LIMIT_MAX_RETRIES = 6
REX_RATE_LIMIT_BACKOFF_BASE = 2.0
REX_RATE_LIMIT_BACKOFF_MAX = 30.0
REX_FAILED_PRODUCT_RETRY_PASSES = 2
REX_FAILED_PRODUCT_RETRY_DELAY = 6.0
REX_USE_CURL_CFFI_FALLBACK = True
REX_CURL_IMPERSONATE = "chrome"
REX_SHOW_RATE_LIMIT_WAIT = True

# 備援名單只包含當時官方 T-REX 清單頁仍列出的商品；已公告清算或已自官方清單移除者不列入。
# 格式：(ticker, reference_security, target, exposure)
REX_FALLBACK_PRODUCTS = [
    ("RAM", "DRAM", "2X", "Long"),
    ("RAMZ", "DRAM", "-2X", "Short"),
    ("HYNX", "SKHY", "2X", "Long"),
    ("SPAX", "SPCX", "2X", "Long"),
    ("MSTU", "MSTR", "2X", "Long"),
    ("MSTZ", "MSTR", "-2X", "Short"),
    ("NVDX", "NVDA", "2X", "Long"),
    ("NVDQ", "NVDA", "-2X", "Short"),
    ("TSLT", "TSLA", "2X", "Long"),
    ("TSLZ", "TSLA", "-2X", "Short"),
    ("BTCL", "Bitcoin", "2X", "Long"),
    ("BTCZ", "Bitcoin", "-2X", "Short"),
    ("CRWU", "CRWV", "2X", "Long"),
    ("CORD", "CRWV", "-2X", "Short"),
    ("CCUP", "CRCL", "2X", "Long"),
    ("CRCD", "CRCL", "-2X", "Short"),
    ("ROBN", "HOOD", "2X", "Long"),
    ("ETU", "Ether", "2X", "Long"),
    ("NFLU", "NFLX", "2X", "Long"),
    ("GMEU", "GME", "2X", "Long"),
    ("DJTU", "DJT", "2X", "Long"),
    ("AAPX", "AAPL", "2X", "Long"),
    ("GOOX", "GOOG", "2X", "Long"),
    ("MSFX", "MSFT", "2X", "Long"),
    ("RBLU", "RBLX", "2X", "Long"),
    ("BMNU", "BMNR", "2X", "Long"),
    ("GLXU", "GLXY", "2X", "Long"),
    ("TTDU", "TTD", "2X", "Long"),
    ("KTUP", "KTOS", "2X", "Long"),
    ("SMUP", "SMR", "2X", "Long"),
    ("AFRU", "AFRM", "2X", "Long"),
    ("SNOU", "SNOW", "2X", "Long"),
    ("SBTU", "SBET", "2X", "Long"),
    ("CIFU", "CIFR", "2X", "Long"),
    ("EOSU", "EOSE", "2X", "Long"),
    ("RDWU", "RDW", "2X", "Long"),
    ("FGRU", "FIGR", "2X", "Long"),
    ("APHU", "APH", "2X", "Long"),
    ("SNDU", "SNDK", "2X", "Long"),
    ("AXTU", "AXTI", "2X", "Long"),
    ("LITU", "LITE", "2X", "Long"),
    ("ASUP", "ASTS", "2X", "Long"),
    ("TEUP", "TE", "2X", "Long"),
]


# v3.8.45：GraniteShares 官方全部槓桿／反向單一股票 ETF。
# 每次執行優先解析官方 Leveraged 頁面；官方頁明確標示 Fund Delisting 的商品不納入快照。
# 商品頁畫面在 Colab Headless Chromium 可能只顯示「--」，因此核心資料改讀商品頁官方 holdings XLS：
# - holdings 檔名日期 -> meta_asof / NAV date
# - Position Date -> 下一交易日持倉日期（僅供檢視）
# - NAV/Share -> NAV
# - Shares Outstanding -> 流通股數
# - AUM = NAV × Shares Outstanding
# Closing Price 優先取 GraniteShares 官方商品頁；若官方畫面未渲染，才使用 Yahoo Finance
# 同一交易日的未調整收盤價補值，Premium/Discount 再由 Market Price 與官方 NAV 計算。
GRANITESHARES_LEVERAGED_PRODUCT_LIST_URL = "https://graniteshares.com/etfs/leveraged/"
GRANITESHARES_PRODUCT_URL_TEMPLATE = "https://graniteshares.com/etfs/{ticker}/"
GRANITESHARES_DYNAMIC_LIST_MIN_COUNT = 25
GRANITESHARES_EXCLUDE_DELISTING = True
GRANITESHARES_EXCLUDED_TICKERS = {"LCDL"}
GRANITESHARES_PAGE_LOAD_TIMEOUT_MS = 45_000
GRANITESHARES_FIELD_WAIT_TIMEOUT_MS = 7_000
GRANITESHARES_REQUEST_DELAY_MS = 220
GRANITESHARES_SHOW_PROGRESS = True
# v3.8.45 預設略過已確認在 Colab 顯示 -- 的 GraniteShares Headless 商品頁，直接使用官方 XLS 檔名日期 + Yahoo 完全同日收盤。
GRANITESHARES_USE_PRODUCT_PAGE_PLAYWRIGHT = False
GRANITESHARES_HOLDINGS_XLS_TIMEOUT = 45
GRANITESHARES_HOLDINGS_XLS_MAX_RETRIES = 3
GRANITESHARES_HOLDINGS_MAX_WORKERS = 6
GRANITESHARES_USE_YAHOO_MARKET_PRICE_FALLBACK = True
GRANITESHARES_YAHOO_TIMEOUT = 25
GRANITESHARES_YAHOO_MAX_RETRIES = 3

# 2026-08-01 官方 Leveraged 頁面備援名單；LCDL 已標示 Fund Delisting，故不列入。
# 格式：(ticker, reference_security, target, exposure)
GRANITESHARES_FALLBACK_PRODUCTS = [
    ("AAPB", "AAPL", "2X", "Long"),
    ("AMDL", "AMD", "2X", "Long"),
    ("AMZZ", "AMZN", "2X", "Long"),
    ("AVGU", "AVGO", "2X", "Long"),
    ("BABX", "BABA", "2X", "Long"),
    ("BBUL", "BB", "2X", "Long"),
    ("BTDL", "BTDR", "2X", "Long"),
    ("CONI", "COIN", "-2X", "Short"),
    ("CONL", "COIN", "2X", "Long"),
    ("CRWL", "CRWD", "2X", "Long"),
    ("DLLL", "DELL", "2X", "Long"),
    ("FBL", "META", "2X", "Long"),
    ("GOU", "GOOGL", "2X", "Long"),
    ("INTW", "INTC", "2X", "Long"),
    ("IONL", "IONQ", "2X", "Long"),
    ("ISUL", "ISRG", "2X", "Long"),
    ("MRAL", "MARA", "2X", "Long"),
    ("MSFL", "MSFT", "2X", "Long"),
    ("MSTP", "MSTR", "2X", "Long"),
    ("MULL", "MU", "2X", "Long"),
    ("MVLL", "MRVL", "2X", "Long"),
    ("NBIL", "NBIS", "2X", "Long"),
    ("NOWL", "NOW", "2X", "Long"),
    ("NTAL", "NTAP", "2X", "Long"),
    ("NVD", "NVDA", "-2X", "Short"),
    ("NVDL", "NVDA", "2X", "Long"),
    ("PDDL", "PDD", "2X", "Long"),
    ("PTIR", "PLTR", "2X", "Long"),
    ("PUL", "P", "2X", "Long"),
    ("QCML", "QCOM", "2X", "Long"),
    ("RDTL", "RDDT", "2X", "Long"),
    ("RVNL", "RIVN", "2X", "Long"),
    ("SKDD", "SKHY", "-2X", "Short"),
    ("SKUU", "SKHY", "2X", "Long"),
    ("SMCL", "SMCI", "2X", "Long"),
    ("SNK", "SPCX", "-2X", "Short"),
    ("SPAL", "SPCX", "2X", "Long"),
    ("TDCL", "TDC", "2X", "Long"),
    ("TSDD", "TSLA", "-2X", "Short"),
    ("TSL", "TSLA", "1.25X", "Long"),
    ("TSLR", "TSLA", "2X", "Long"),
    ("TSMU", "TSM", "2X", "Long"),
    ("UBRL", "UBER", "2X", "Long"),
    ("VRTL", "VRT", "2X", "Long"),
]

# v3.8.38：Direxion 價格資料只取官方產品頁，日期定位沿用 v3.8.31 嚴格規則。
# - nav：Direxion 官方產品頁 NAV
# - closing_price（Market Price）：Direxion 官方產品頁 Market Price Closing
# - Premium/Discount：Direxion 官方產品頁；缺值時才由官方 Market Price 與官方 NAV 反推
# - Shares Outstanding：只取 Direxion holdings/<ticker>.csv 的明確欄位
# - CSV TradeDate 僅保留供檢視，不參與日期驗證
# - 官方產品頁 As of 必須與本次 leveraged snapshot 日期相同，才記錄價格、股數與 AUM
# - AUM：Direxion 官方 NAV × Direxion 官方 Shares Outstanding
DIREXION_REQUIRE_PRODUCT_PAGE_DATE_MATCH = True

DIREXION_HOLDINGS_CSV_URL_TEMPLATE = "https://www.direxion.com/holdings/{ticker}.csv"
DIREXION_USE_HOLDINGS_CSV_ENRICHMENT = True
DIREXION_HOLDINGS_CSV_TIMEOUT = 45
DIREXION_HOLDINGS_CSV_MAX_RETRIES = 2

# v3.8.20：Direxion 固定官方產品頁優先使用 curl_cffi 直接讀取。
# curl_cffi 會模擬 Chrome 的 TLS／HTTP 指紋，仍然只連線到 direxion.com 官方網址，
# 可避免一般 requests 在 Colab 被官方 WAF 回覆 403。
DIREXION_USE_CURL_CFFI = True
DIREXION_CURL_IMPERSONATE = "chrome"
DIREXION_CURL_TIMEOUT = 45
DIREXION_CURL_MAX_RETRIES = 2
DIREXION_CURL_REQUEST_DELAY = 0.12
DIREXION_CURL_SHOW_PROGRESS = True

# 只有 curl_cffi 未取得的少數頁面才啟動 Chromium。
# 瀏覽器驅動不再直接使用容易版本不合的 /usr/bin/chromedriver。
DIREXION_USE_BROWSER = True
DIREXION_BROWSER_PAGE_LOAD_TIMEOUT = 35
DIREXION_BROWSER_WAIT_TIMEOUT = 15
DIREXION_BROWSER_MAX_RETRIES = 2
DIREXION_BROWSER_REQUEST_DELAY = 0.20
DIREXION_BROWSER_SHOW_PROGRESS = True

# v3.8.18：Direxion 僅抓取以下科技產業／主題與科技個股槓桿 ETF。
# 清單順序同使用者指定；抓取、儲存及載入舊快照比較時都會套用此清單。
DIREXION_SELECTED_TECH_ETFS = [
    "TECL", "TECS", "TTXU", "TTXD", "SOXL", "SOXS", "TSXU", "TSXD",
    "AIBU", "AIBD", "UBOT", "WEBL", "WEBS", "CWEB", "QQQU", "QQQD", "FNGG",
    "AAPU", "AAPD", "ADBU", "AMUU", "AMDD", "ASMU", "AVL", "AVS",
    "CSCL", "CSCS", "LINT", "MRVU", "MUU", "MUD", "NVDU", "NVDD",
    "QCMU", "QCMD", "SKHL", "TSMX", "TSMZ", "TXNU",
    "MSFU", "MSFD", "ORCU", "ORCS", "PALU", "PALD", "PLTU", "PLTD",
    "GGLL", "GGLS", "METU", "METD", "AMZU", "AMZD", "NFXL", "NFXS", "SHPU", "BABU",
    "TSLL", "TSLS", "LOFF", "PYPU", "SOFA", "CONX", "HODU",
]
DIREXION_SELECTED_TECH_ETF_SET = set(DIREXION_SELECTED_TECH_ETFS)


# v3.8.18：固定 Direxion 官方產品頁 URL。
# 重要：成對的 Bull/Bear ETF 位於同一個官方產品頁，因此會共用 URL。
# 這張表是 Direxion 產品 metadata 的主要入口；
# 基金名稱、Daily Target、NAV、Market Price、Premium/Discount 與 As of 均由產品頁解析；
# 不再先讀 all-etfs／官方 PDF，避免清單頁 403 與 PDF 沒有 product_url 的問題。
DIREXION_SELECTED_PRODUCT_URLS = {
    "TECL": "https://www.direxion.com/product/daily-technology-bull-bear-3x-etfs",
    "TECS": "https://www.direxion.com/product/daily-technology-bull-bear-3x-etfs",
    "TTXU": "https://www.direxion.com/product/daily-technology-top-5-bull-bear-leveraged-inverse-titans-etfs",
    "TTXD": "https://www.direxion.com/product/daily-technology-top-5-bull-bear-leveraged-inverse-titans-etfs",
    "SOXL": "https://www.direxion.com/product/daily-semiconductor-bull-bear-3x-etfs",
    "SOXS": "https://www.direxion.com/product/daily-semiconductor-bull-bear-3x-etfs",
    "TSXU": "https://www.direxion.com/product/daily-semiconductors-top-5-bull-bear-leveraged-inverse-titans-etfs",
    "TSXD": "https://www.direxion.com/product/daily-semiconductors-top-5-bull-bear-leveraged-inverse-titans-etfs",
    "AIBU": "https://www.direxion.com/product/daily-ai-big-data-bull-bear-2x-etfs",
    "AIBD": "https://www.direxion.com/product/daily-ai-big-data-bull-bear-2x-etfs",
    "UBOT": "https://www.direxion.com/product/daily-robotics-artificial-intelligence-automation-index-bull-2x-etf",
    "WEBL": "https://www.direxion.com/product/daily-dow-jones-internet-bull-bear-3x-etfs",
    "WEBS": "https://www.direxion.com/product/daily-dow-jones-internet-bull-bear-3x-etfs",
    "CWEB": "https://www.direxion.com/product/daily-csi-china-internet-index-bull-2x-etf",
    "QQQU": "https://www.direxion.com/product/daily-magnificent-7-bull-2x-bear-1x-etfs",
    "QQQD": "https://www.direxion.com/product/daily-magnificent-7-bull-2x-bear-1x-etfs",
    "FNGG": "https://www.direxion.com/product/daily-nyse-fang-bull-2x-shares",
    "AAPU": "https://www.direxion.com/product/daily-aapl-bull-and-bear-leveraged-single-stock-etfs",
    "AAPD": "https://www.direxion.com/product/daily-aapl-bull-and-bear-leveraged-single-stock-etfs",
    "ADBU": "https://www.direxion.com/product/daily-adbe-bull-leveraged-single-stock-etf",
    "AMUU": "https://www.direxion.com/product/daily-amd-bull-and-bear-leveraged-single-stock-etfs",
    "AMDD": "https://www.direxion.com/product/daily-amd-bull-and-bear-leveraged-single-stock-etfs",
    "ASMU": "https://www.direxion.com/product/daily-asml-bull-leveraged-single-stock-etf",
    "AVL": "https://www.direxion.com/product/daily-avgo-bull-and-bear-leveraged-single-stock-etfs",
    "AVS": "https://www.direxion.com/product/daily-avgo-bull-and-bear-leveraged-single-stock-etfs",
    "CSCL": "https://www.direxion.com/product/daily-csco-bull-and-bear-leveraged-single-stock-etfs",
    "CSCS": "https://www.direxion.com/product/daily-csco-bull-and-bear-leveraged-single-stock-etfs",
    "LINT": "https://www.direxion.com/product/daily-intc-bull-leveraged-single-stock-etf",
    "MRVU": "https://www.direxion.com/product/daily-mrvl-bull-leveraged-single-stock-etf",
    "MUU": "https://www.direxion.com/product/daily-mu-bull-and-bear-leveraged-single-stock-etfs",
    "MUD": "https://www.direxion.com/product/daily-mu-bull-and-bear-leveraged-single-stock-etfs",
    "NVDU": "https://www.direxion.com/product/daily-nvda-bull-and-bear-leveraged-single-stock-etfs",
    "NVDD": "https://www.direxion.com/product/daily-nvda-bull-and-bear-leveraged-single-stock-etfs",
    "QCMU": "https://www.direxion.com/product/daily-qcom-bull-and-bear-leveraged-single-stock-etfs",
    "QCMD": "https://www.direxion.com/product/daily-qcom-bull-and-bear-leveraged-single-stock-etfs",
    "SKHL": "https://www.direxion.com/product/daily-sk-hynix-bull-etf-skhl",
    "TSMX": "https://www.direxion.com/product/daily-tsm-bull-and-bear-leveraged-single-stock-etfs",
    "TSMZ": "https://www.direxion.com/product/daily-tsm-bull-and-bear-leveraged-single-stock-etfs",
    "TXNU": "https://www.direxion.com/product/daily-txn-bull-leveraged-single-stock-etf",
    "MSFU": "https://www.direxion.com/product/daily-msft-bull-and-bear-leveraged-single-stock-etfs",
    "MSFD": "https://www.direxion.com/product/daily-msft-bull-and-bear-leveraged-single-stock-etfs",
    "ORCU": "https://www.direxion.com/product/daily-orcl-bull-bear-leveraged-inverse-single-stock-etfs",
    "ORCS": "https://www.direxion.com/product/daily-orcl-bull-bear-leveraged-inverse-single-stock-etfs",
    "PALU": "https://www.direxion.com/product/daily-panw-bull-and-bear-leveraged-single-stock-etfs",
    "PALD": "https://www.direxion.com/product/daily-panw-bull-and-bear-leveraged-single-stock-etfs",
    "PLTU": "https://www.direxion.com/product/daily-pltr-bull-and-bear-leveraged-single-stock-etfs",
    "PLTD": "https://www.direxion.com/product/daily-pltr-bull-and-bear-leveraged-single-stock-etfs",
    "GGLL": "https://www.direxion.com/product/daily-googl-bull-and-bear-leveraged-single-stock-etfs",
    "GGLS": "https://www.direxion.com/product/daily-googl-bull-and-bear-leveraged-single-stock-etfs",
    "METU": "https://www.direxion.com/product/daily-meta-bull-and-bear-leveraged-single-stock-etfs",
    "METD": "https://www.direxion.com/product/daily-meta-bull-and-bear-leveraged-single-stock-etfs",
    "AMZU": "https://www.direxion.com/product/daily-amzn-bull-and-bear-leveraged-single-stock-etfs",
    "AMZD": "https://www.direxion.com/product/daily-amzn-bull-and-bear-leveraged-single-stock-etfs",
    "NFXL": "https://www.direxion.com/product/daily-nflx-bull-and-bear-leveraged-single-stock-etfs",
    "NFXS": "https://www.direxion.com/product/daily-nflx-bull-and-bear-leveraged-single-stock-etfs",
    "SHPU": "https://www.direxion.com/product/daily-shop-bull-leveraged-single-stock-etf",
    "BABU": "https://www.direxion.com/product/daily-baba-bull-leveraged-single-stock-etf",
    "TSLL": "https://www.direxion.com/product/daily-tsla-bull-and-bear-leveraged-single-stock-etfs",
    "TSLS": "https://www.direxion.com/product/daily-tsla-bull-and-bear-leveraged-single-stock-etfs",
    "LOFF": "https://www.direxion.com/product/daily-spacex-bull-etf-loff",
    "PYPU": "https://www.direxion.com/product/daily-pypl-bull-leveraged-single-stock-etf",
    "SOFA": "https://www.direxion.com/product/daily-sofi-bull-leveraged-single-stock-etf",
    "CONX": "https://www.direxion.com/product/daily-coin-bull-leveraged-single-stock-etf",
    "HODU": "https://www.direxion.com/product/daily-hood-bull-leveraged-single-stock-etf",
}

if set(DIREXION_SELECTED_PRODUCT_URLS) != DIREXION_SELECTED_TECH_ETF_SET:
    missing = sorted(DIREXION_SELECTED_TECH_ETF_SET - set(DIREXION_SELECTED_PRODUCT_URLS))
    extra = sorted(set(DIREXION_SELECTED_PRODUCT_URLS) - DIREXION_SELECTED_TECH_ETF_SET)
    raise RuntimeError(f"Direxion 固定 URL 清單不完整：missing={missing}, extra={extra}")

# 2026-07-25 官方產品表 fallback。正常情況會直接解析 TRADR_PRODUCT_LIST_URL，
# 因此日後官方新增 ETF 不必手動修改這份清單。
TRADR_FALLBACK_PRODUCTS = [
    ("AAOX", "Tradr 2X Long AAOI Daily ETF", "AAOI", "2X", "Long", "Daily", "03/23/2026", "Yes"),
    ("AAOZ", "Tradr 2X Short AAOI Daily ETF", "AAOI", "-2X", "Short", "Daily", "07/14/2026", "Yes"),
    ("AMZO", "Tradr 2X Short AMZN Daily ETF", "AMZN", "2X", "Short", "Daily", "03/23/2026", "Yes"),
    ("APLX", "Tradr 2X Long APLD Daily ETF", "APLD", "2X", "Long", "Daily", "09/08/2025", "Yes"),
    ("APLZ", "Tradr 2X Short APLD Daily ETF", "APLD", "-2X", "Short", "Daily", "01/21/2026", "Yes"),
    ("APPX", "Tradr 2X Long APP Daily ETF", "APP", "2X", "Long", "Daily", "04/24/2025", "Yes"),
    ("ARCX", "Tradr 2X Long ACHR Daily ETF", "ACHR", "2X", "Long", "Daily", "06/09/2025", "Yes"),
    ("ASTX", "Tradr 2X Long ASTS Daily ETF", "ASTS", "2X", "Long", "Daily", "07/10/2025", "Yes"),
    ("AXTX", "Tradr 2X Long AXTI Daily ETF", "AXTI", "2X", "Long", "Daily", "04/23/2026", "Yes"),
    ("BEX", "Tradr 2X Long BE Daily ETF", "BE", "2X", "Long", "Daily", "11/12/2025", "Yes"),
    ("BEZ", "Tradr 2X Short BE Daily ETF", "BE", "2X", "Short", "Daily", "02/10/2026", "Yes"),
    ("CBRX", "Tradr 2X Long CBRS Daily ETF", "CBRS", "2X", "Long", "Daily", "05/28/2026", "Yes"),
    ("CBRZ", "Tradr 2X Short CBRS Daily ETF", "CBRS", "-2X", "Short", "Daily", "05/28/2026", "Yes"),
    ("CEGX", "Tradr 2X Long CEG Daily ETF", "CEG", "2X", "Long", "Daily", "07/10/2025", "Yes"),
    ("CIEX", "Tradr 2X Long CIEN Daily ETF", "CIEN", "2X", "Long", "Daily", "06/30/2026", "No"),
    ("CLSX", "Tradr 2X Long CLSK Daily ETF", "CLSK", "2X", "Long", "Daily", "09/15/2025", "Yes"),
    ("COHX", "Tradr 2X Long COHR Daily ETF", "COHR", "2X", "Long", "Daily", "02/18/2026", "Yes"),
    ("COZX", "Tradr 2X Long CORZ Daily ETF", "CORZ", "2X", "Long", "Daily", "11/05/2025", "Yes"),
    ("CPNX", "Tradr 2X Long CPNG Daily ETF", "CPNG", "2X", "Long", "Daily", "04/23/2026", "Yes"),
    ("CRDU", "Tradr 2X Long CRDO Daily ETF", "CRDO", "2X", "Long", "Daily", "09/15/2025", "Yes"),
    ("CRMX", "Tradr 2X Long CRML Daily ETF", "CRML", "2X", "Long", "Daily", "01/12/2026", "Yes"),
    ("CSEX", "Tradr 2X Long CLS Daily ETF", "CLS", "2X", "Long", "Daily", "11/12/2025", "Yes"),
    ("CWVX", "Tradr 2X Long CRWV Daily ETF", "CRWV", "2X", "Long", "Daily", "07/10/2025", "Yes"),
    ("FLYT", "Tradr 2X Long FLY Daily ETF", "FLY", "2X", "Long", "Daily", "10/22/2025", "Yes"),
    ("GEVX", "Tradr 2X Long GEV Daily ETF", "GEV", "2X", "Long", "Daily", "07/10/2025", "Yes"),
    ("IBX", "Tradr 2X Long IBM Daily ETF", "IBM", "2X", "Long", "Daily", "03/23/2026", "Yes"),
    ("IREX", "Tradr 2X Long IREN Daily ETF", "IREN", "2X", "Long", "Daily", "10/22/2025", "Yes"),
    ("IREZ", "Tradr 2X Short IREN Daily ETF", "IREN", "-2X", "Short", "Daily", "01/21/2026", "Yes"),
    ("JOBX", "Tradr 2X Long JOBY Daily ETF", "JOBY", "2X", "Long", "Daily", "09/08/2025", "Yes"),
    ("LABX", "Tradr 2X Long ALAB Daily ETF", "ALAB", "2X", "Long", "Daily", "08/11/2025", "Yes"),
    ("LEUX", "Tradr 2X Long LEU Daily ETF", "LEU", "2X", "Long", "Daily", "02/18/2026", "Yes"),
    ("LITX", "Tradr 2X Long LITE Daily ETF", "LITE", "2X", "Long", "Daily", "01/26/2026", "Yes"),
    ("LITZ", "Tradr 2X Short LITE Daily ETF", "LITE", "2X", "Short", "Daily", "04/22/2026", "Yes"),
    ("LRCU", "Tradr 2X Long LRCX Daily ETF", "LRCX", "2X", "Long", "Daily", "08/18/2025", "Yes"),
    ("MCHU", "Tradr 2X Long MCHP Daily ETF", "MCHP", "2X", "Long", "Daily", "05/28/2026", "Yes"),
    ("MPWX", "Tradr 2X Long MPWR Daily ETF", "MPWR", "2X", "Long", "Daily", "04/23/2026", "Yes"),
    ("MQQQ", "Tradr 2X Long Innovation 100 Monthly ETF", "Invesco QQQ®", "2X", "Long", "Monthly", "08/30/2024", "Yes"),
    ("NBIZ", "Tradr 2X Short NBIS Daily ETF", "NBIS", "-2X", "Short", "Daily", "01/21/2026", "Yes"),
    ("NEBX", "Tradr 2X Long NBIS Daily ETF", "NBIS", "2X", "Long", "Daily", "09/08/2025", "Yes"),
    ("NVDS", "Tradr 1.5X Short NVDA Daily ETF", "NVDA", "-1.5X", "Short", "Daily", "07/13/2022", "Yes"),
    ("NVTX", "Tradr 2X Long NVTS Daily ETF", "NVTS", "2X", "Long", "Daily", "09/08/2025", "Yes"),
    ("NXPX", "Tradr 2X Long NXPI Daily ETF", "NXPI", "2X", "Long", "Daily", "05/28/2026", "Yes"),
    ("ONDU", "Tradr 2X Long ONDS Daily ETF", "ONDS", "2X", "Long", "Daily", "01/12/2026", "Yes"),
    ("ONX", "Tradr 2X Long ON Daily ETF", "ON", "2X", "Long", "Daily", "05/28/2026", "Yes"),
    ("OPEX", "Tradr 2X Long OPEN Daily ETF", "OPEN", "2X", "Long", "Daily", "10/22/2025", "Yes"),
    ("ORCZ", "Tradr 2X Short ORCL Daily ETF", "ORCL", "-2X", "Short", "Daily", "07/14/2026", "Yes"),
    ("PATX", "Tradr 2X Long PATH Daily ETF", "PATH", "2X", "Long", "Daily", "01/12/2026", "Yes"),
    ("PONX", "Tradr 2X Long PONY Daily ETF", "PONY", "2X", "Long", "Daily", "09/08/2025", "Yes"),
    ("QBTX", "Tradr 2X Long QBTS Daily ETF", "QBTS", "2X", "Long", "Daily", "04/24/2025", "Yes"),
    ("QNTU", "Tradr 2X Long QNT Daily ETF", "QNT", "2X", "Long", "Daily", "06/30/2026", "Yes"),
    ("QQQP", "Tradr 2X Long Innovation 100 Quarterly ETF", "Invesco QQQ®", "2X", "Long", "Quarterly", "09/30/2024", "Yes"),
    ("QUBX", "Tradr 2X Long QUBT Daily ETF", "QUBT", "2X", "Long", "Daily", "06/23/2025", "Yes"),
    ("RGTU", "Tradr 2X Long RGTI Daily ETF", "RGTI", "2X", "Long", "Daily", "06/23/2025", "Yes"),
    ("RMBX", "Tradr 2X Long RMBS Daily ETF", "RMBS", "2X", "Long", "Daily", "06/30/2026", "Yes"),
    ("SARK", "Tradr 1X Short Innovation Daily ETF", "ARKK", "-1X", "Short", "Daily", "11/05/2021", "Yes"),
    ("SMU", "Tradr 2X Long SMR Daily ETF", "SMR", "2X", "Long", "Daily", "07/10/2025", "Yes"),
    ("SMZ", "Tradr 2X Short SMR Daily ETF", "SMR", "2X", "Short", "Daily", "02/10/2026", "Yes"),
    ("SNDQ", "Tradr 2X Short SNDK Daily ETF", "SNDK", "2X", "Short", "Daily", "04/22/2026", "Yes"),
    ("SNXX", "Tradr 2X Long SNDK Daily ETF", "SNDK", "2X", "Long", "Daily", "01/26/2026", "Yes"),
    ("SPCG", "Tradr 2X Short SpaceX Daily ETF", "SPCX", "2X", "Short", "Daily", "06/12/2026", "Yes"),
    ("SPCM", "Tradr 2X Long SpaceX Daily ETF", "SPCX", "2X", "Long", "Daily", "06/12/2026", "Yes"),
    ("SPYQ", "Tradr 2X Long SPY Quarterly ETF", "SPY", "2X", "Long", "Quarterly", "09/30/2024", "Yes"),
    ("STXX", "Tradr 2X Long STX Daily ETF", "STX", "2X", "Long", "Daily", "04/23/2026", "Yes"),
    ("TARK", "Tradr 2X Long Innovation ETF", "ARKK", "2X", "Long", "Daily", "05/02/2022", "Yes"),
    ("TEMT", "Tradr 2X Long TEM Daily ETF", "TEM", "2X", "Long", "Daily", "05/12/2025", "Yes"),
    ("TSEU", "Tradr 2X Long TSEM Daily ETF", "TSEM", "2X", "Long", "Daily", "06/30/2026", "No"),
    ("TSLQ", "Tradr 2X Short TSLA Daily ETF", "TSLA", "-2X", "Short", "Daily", "07/13/2022", "Yes"),
    ("TTMX", "Tradr 2X Long TTMI Daily ETF", "TTMI", "2X", "Long", "Daily", "06/30/2026", "Yes"),
    ("UNX", "Tradr 2X Long U Daily ETF", "U", "2X", "Long", "Daily", "09/15/2025", "Yes"),
    ("UPSX", "Tradr 2X Long UPST Daily ETF", "UPST", "2X", "Long", "Daily", "06/09/2025", "Yes"),
    ("USAX", "Tradr 2X Long USAR Daily ETF", "USAR", "2X", "Long", "Daily", "01/12/2026", "Yes"),
    ("WDCX", "Tradr 2X Long WDC Daily ETF", "WDC", "2X", "Long", "Daily", "01/26/2026", "Yes"),
    ("WULX", "Tradr 2X Long WULF Daily ETF", "WULF", "2X", "Long", "Daily", "10/22/2025", "Yes"),
    ("XNDX", "Tradr 2X Long XNDU Daily ETF", "XNDU", "2X", "Long", "Daily", "05/06/2026", "Yes"),
]

# Google Drive 輸出位置；若不想掛載 Drive，改成 False，檔案會存 /content
USE_GOOGLE_DRIVE = False
DRIVE_OUTPUT_DIR = "/content/drive/MyDrive/股票/US_ETF_Flow_Free/SPDR_Tema_Tech_ETF_Snapshots"
LOCAL_OUTPUT_DIR = os.getcwd()

# 是否保存 raw holdings xlsx，方便日後 debug SSGA 欄位改版；最小化使用可維持 False
SAVE_RAW_XLSX = False

# v3.8.10 最小改動：比較報告中，以下主動 ETF 的整列填入淺黃色。
# JTEK 即使目前未加入抓取來源，未來資料列出現時仍會自動套色。
ACTIVE_ETF_TICKERS = {
    "DRAM", "LYTE", "BAI", "JTEK", "IDEF", "MAGS", "CHAT", "NASA", "IETC", "VOLT", "DISK", "LAZR",
}
ACTIVE_ETF_ROW_FILL_COLOR = "FFF2CC"  # Excel 淺黃色

# 最小改動新增：
# True 時，meta 與 holdings 各自用自己的 as-of 日期保存：
# - meta 使用 SSGA fund page 的 META_ASOF，存成 {SNAPSHOT_PREFIX}_meta_<META_ASOF>.csv
# - holdings 使用 XLSX 內部「Holdings: As of」日期，存成 {SNAPSHOT_PREFIX}_holdings_<holding_asof>.csv
# 這樣當 META_ASOF 已更新、但 holdings daily XLSX 還停在前一日時，
# 可以先保存 meta_<META_ASOF>.csv，等 holdings 更新後再補齊 holdings_<META_ASOF>.csv。
# v3.7 strict：不再另外建立 meta_<holding_asof>.csv alias，避免檔名日期與內容 as-of 不一致。
SAVE_META_AND_HOLDINGS_BY_OWN_ASOF = True

# v3.7 最小改動：嚴格日期模式
# 避免把 meta_asof=20260708 的資料另存成 spdr_tema_tech_etf_meta_20260707.csv。
# 檔名日期只代表該 CSV 內部實際 as-of 日期；若 meta/holdings 不同日，只保存各自真實日期，
# 不再建立容易混淆的「官方檔名 alias」。
STRICT_ASOF_FILENAME_CHECK = True
CREATE_COMPARE_META_ALIAS = False

# SSGA Fund Page slug：用於抓 NAV / Shares Outstanding / AUM
# holdings XLSX 則用通用網址，不依賴 slug。
SSGA_PAGE_SLUGS = {
    "GLD": "spdr-gold-shares-gld",
    "XBI": "state-street-spdr-sp-biotech-etf-xbi",
    # 道瓊工業平均指數
    "DIA": "state-street-spdr-dow-jones-industrial-average-etf-trust-dia",
    # 科技 / 半導體 / 軟體
    "XLK": "state-street-technology-select-sector-spdr-etf-xlk",
    "XSD": "state-street-spdr-sp-semiconductor-etf-xsd",
    "XSW": "state-street-spdr-sp-software-services-etf-xsw",
    "XNTK": "state-street-spdr-nyse-technology-etf-xntk",
    "XITK": "state-street-spdr-factset-innovative-technology-etf-xitk",
    # 產業類股
    "XLI": "state-street-industrial-select-sector-spdr-etf-xli",
    "XLV": "state-street-health-care-select-sector-spdr-etf-xlv",
    "XLP": "state-street-consumer-staples-select-sector-spdr-etf-xlp",
    "XLF": "state-street-financial-select-sector-spdr-etf-xlf",
    "XLY": "state-street-consumer-discretionary-select-sector-spdr-etf-xly",
    "XLU": "state-street-utilities-select-sector-spdr-etf-xlu",
    "XLB": "state-street-materials-select-sector-spdr-etf-xlb",
    "XLRE": "state-street-real-estate-select-sector-spdr-etf-xlre",
    "XLC": "state-street-communication-services-select-sector-spdr-etf-xlc",
    # 能源 / AI 電力鏈
    "XLE": "state-street-energy-select-sector-spdr-etf-xle",
    "XOP": "state-street-spdr-sp-oil-gas-exploration-production-etf-xop",
    "XES": "state-street-spdr-sp-oil-gas-equipment-services-etf-xes",
    "CNRG": "state-street-spdr-sp-kensho-clean-power-etf-cnrg",
}

# 最小改動新增 v3：快照檔名前綴集中管理。
# 若你想完全沿用舊檔名，可改回 "spdr_tech_etf"；
# 這版預設改成 spdr_tema_tech_etf，避免新增 Tema ETF 後檔名語意混淆。
SNAPSHOT_PREFIX = "spdr_tema_tech_etf"

# 最小改動新增：ETF 資料來源。
# - SSGA：沿用原本 holdings daily XLSX + fund page
# - Tema：DISK / LAZR 使用 Tema 官方 holdings CSV + fund page
ETF_PROVIDER = {
    "GLD": "ssga", "XBI": "ssga", "BOTZ": "globalx", "PPA": "invesco",
    # Cybersecurity ETFs (pages.3): dedicated official sources
    "CIBR": "firsttrust", "HACK": "amplify", "BUG": "globalx",
    # SPDR / SSGA
    "DIA": "ssga", "XLK": "ssga", "XLI": "ssga", "XLV": "ssga", "XLP": "ssga", "XLF": "ssga", "XLY": "ssga",
    "XLU": "ssga", "XLB": "ssga", "XLRE": "ssga", "XLC": "ssga",
    "XSD": "ssga", "XSW": "ssga", "XNTK": "ssga", "XITK": "ssga",
    "XLE": "ssga", "XOP": "ssga", "XES": "ssga", "CNRG": "ssga",

    # Tema
    "DISK": "tema", "LAZR": "tema", "VOLT": "tema", "NASA": "tema",

    # Roundhill（記憶體 / 光子光學 / 生成式 AI / 大型科技 / 元宇宙與電競 / 人形機器人）
    "DRAM": "roundhill", "LYTE": "roundhill", "CHAT": "roundhill", "MAGS": "roundhill",
    "METV": "roundhill", "NERD": "roundhill", "HUMN": "roundhill",

    # VanEck
    "SMH": "vaneck", "SMHX": "vaneck", "ESPO": "vaneck", "DAPP": "vaneck",
    "HAP": "vaneck", "NLR": "vaneck", "EINC": "vaneck", "SMOG": "vaneck",

    # iShares / BlackRock
    "SOXX": "ishares", "IYW": "ishares", "IGV": "ishares", "IGM": "ishares", "IXN": "ishares", "IWM": "ishares", "EWT": "ishares", "EWJ": "ishares", "EWY": "ishares",
    "ARTY": "ishares", "BAI": "ishares", "IDEF": "ishares", "IETC": "ishares", "XT": "ishares", "IDGT": "ishares", "IDRV": "ishares", "IBLC": "ishares",
    "ICLN": "ishares", "IXC": "ishares", "IYE": "ishares", "IEO": "ishares", "IEZ": "ishares",
    "IGE": "ishares", "POWR": "ishares", "ETEC": "ishares", "ILIT": "ishares",
    "IYC": "ishares", "IYF": "ishares", "IYG": "ishares", "IYH": "ishares", "IYJ": "ishares", "IYK": "ishares", "IYM": "ishares", "IYR": "ishares", "IYT": "ishares", "IYY": "ishares", "IYZ": "ishares", "IXG": "ishares", "IXJ": "ishares", "IXP": "ishares",
}

# Roundhill Investments：DRAM 發行商，以及其科技 / AI 類 ETF。
ROUNDHILL_PAGE_URLS = {
    "DRAM": "https://www.roundhillinvestments.com/etf/dram/",
    "LYTE": "https://www.roundhillinvestments.com/etf/lyte/",
    "CHAT": "https://www.roundhillinvestments.com/etf/chat/",
    "MAGS": "https://www.roundhillinvestments.com/etf/mags/",
    "METV": "https://www.roundhillinvestments.com/etf/metv/",
    "NERD": "https://www.roundhillinvestments.com/etf/nerd/",
    "HUMN": "https://www.roundhillinvestments.com/etf/humn/",
    # v3.8.39：槓桿 ETF 商品頁；不加入主 holdings 預設清單，只供「槓桿ETF」流程使用。
    "MAGX": "https://www.roundhillinvestments.com/etf/magx/",
    "RAM": "https://www.roundhillinvestments.com/etf/ram/",
}

TEMA_PAGE_URLS = {
    "DISK": "https://temaetfs.com/disk",
    "LAZR": "https://temaetfs.com/lazr",
    "VOLT": "https://temaetfs.com/volt",
    "NASA": "https://temaetfs.com/nasa",
}

TEMA_HOLDINGS_CSV_URLS = {
    "DISK": "https://temaetfs.com/hubfs/Website/Holdings/DISK-holdings.csv",
    "LAZR": "https://temaetfs.com/hubfs/Website/Holdings/LAZR-holdings.csv",
    "VOLT": "https://temaetfs.com/hubfs/Website/Holdings/VOLT-holdings.csv",
    "NASA": "https://temaetfs.com/hubfs/Website/Holdings/NASA-holdings.csv",
}

# 程式會先抓 CSV，失敗才試 XLSX / 頁面 Top 10 fallback。
TEMA_HOLDINGS_XLSX_URLS = {
    "DISK": "https://temaetfs.com/hubfs/Website/Holdings/DISK-holdings.xlsx",
    "LAZR": "https://temaetfs.com/hubfs/Website/Holdings/LAZR-holdings.xlsx",
    "VOLT": "https://temaetfs.com/hubfs/Website/Holdings/VOLT-holdings.xlsx",
    "NASA": "https://temaetfs.com/hubfs/Website/Holdings/NASA-holdings.xlsx",
}

# 最小改動新增：VanEck / iShares 官方資料來源。
# SMH：優先用 VanEck Download XLS / Get holdings JSON，失敗再用頁面 Holdings fallback。
# SOXX：優先用 iShares Data Download CSV/XLS，失敗再用頁面 meta fallback。
VANECK_PAGE_URLS = {
    "SMH": "https://www.vaneck.com/us/en/investments/semiconductor-etf-smh/",
    "SMHX": "https://www.vaneck.com/us/en/investments/fabless-semiconductor-etf-smhx/",
    "ESPO": "https://www.vaneck.com/us/en/investments/video-gaming-esports-etf-espo/",
    "DAPP": "https://www.vaneck.com/us/en/investments/digital-transformation-etf-dapp/",
    "HAP": "https://www.vaneck.com/us/en/investments/natural-resources-etf-hap/",
    "NLR": "https://www.vaneck.com/us/en/investments/uranium-nuclear-energy-etf-nlr/",
    "EINC": "https://www.vaneck.com/us/en/investments/energy-income-etf-einc/",
    "SMOG": "https://www.vaneck.com/us/en/investments/low-carbon-energy-etf-smog/",
}

VANECK_HOLDINGS_XLS_URLS = {
    "SMH": [
        "https://www.vaneck.com/us/en/investments/semiconductor-etf-smh/downloads/holdings/",
    ],
}

VANECK_HOLDINGS_JSON_URLS = {
    "SMH": [
        "https://www.vaneck.com/Main/HoldingsBlock/GetDataset/?blockId=144458&pageId=233107&ticker=SMH",
    ],
}

ISHARES_PAGE_URLS = {
    # 科技 / 半導體 / 軟體 / AI
    "SOXX": "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf",
    "IYW": "https://www.ishares.com/us/products/239522/ishares-u-s-technology-etf",
    "IGV": "https://www.ishares.com/us/products/239771/ishares-north-american-techsoftware-etf",
    "IGM": "https://www.ishares.com/us/products/239769/ishares-north-american-tech-etf",
    "IXN": "https://www.ishares.com/us/products/239750/ishares-global-tech-etf",
    "IWM": "https://www.ishares.com/us/products/239710/ishares-russell-2000-etf",
    # 台灣股票｜iShares MSCI Taiwan ETF，portfolioId=239686（自動生成官方 fundDownload / AJAX URL）
    "EWT": "https://www.ishares.com/us/products/239686/ishares-msci-taiwan-etf-ewt",
    # 日本股票｜iShares MSCI Japan ETF，portfolioId=239665
    "EWJ": "https://www.ishares.com/us/products/239665/ishares-msci-japan-etf",
    # 韓國股票｜iShares MSCI South Korea ETF，portfolioId=239681
    "EWY": "https://www.ishares.com/us/products/239681/ishares-msci-south-korea-etf-ewy",
    "ARTY": "https://www.ishares.com/us/products/297905/ishares-future-ai-tech-etf",
    "BAI": "https://www.ishares.com/us/products/339081/ishares-a-i-innovation-and-tech-active-etf",
    "IDEF": "https://www.ishares.com/us/products/343529/ishares-defense-industrials-active-etf",
    "IETC": "https://www.ishares.com/us/products/292425/ishares-us-tech-independence-focused-etf",
    "XT": "https://www.ishares.com/us/products/272532/ishares-exponential-technologies-etf",
    "IDGT": "https://www.ishares.com/us/products/239770/ishares-north-american-techmultimedia-networking-etf",
    "IDRV": "https://www.ishares.com/us/products/307332/ishares-self-driving-ev-and-tech-etf",
    "IBLC": "https://www.ishares.com/us/products/326614/ishares-blockchain-and-tech-etf",

    # 能源 / 清潔能源 / AI 電力鏈
    "ICLN": "https://www.ishares.com/us/products/239738/ishares-global-clean-energy-etf",
    "IXC": "https://www.ishares.com/us/products/239741/ishares-global-energy-etf",
    "IYE": "https://www.ishares.com/us/products/239507/ishares-u-s-energy-etf",
    "IEO": "https://www.ishares.com/us/products/239517/ishares-us-oil-gas-exploration-production-etf",
    "IEZ": "https://www.ishares.com/us/products/239518/ishares-us-oil-equipment-services-etf",
    "IGE": "https://www.ishares.com/us/products/239768/ishares-north-american-natural-resources-etf",
    "POWR": "https://www.ishares.com/us/products/239653/ishares-msci-global-energy-producers-etf",
    "ETEC": "https://www.ishares.com/us/products/331244/ishares-breakthrough-environmental-solutions-etf",
    "ILIT": "https://www.ishares.com/us/products/332281/ishares-lithium-miners-and-producers-etf",
    "IYC": "https://www.ishares.com/us/products/239506/ishares-u-s-consumer-discretionary-etf",
    "IYF": "https://www.ishares.com/us/products/239508/ishares-u-s-financials-etf",
    "IYG": "https://www.ishares.com/us/products/239509/ishares-u-s-financial-services-etf",
    "IYH": "https://www.ishares.com/us/products/239511/ishares-u-s-healthcare-etf",
    "IYJ": "https://www.ishares.com/us/products/239514/ishares-u-s-industrials-etf",
    "IYK": "https://www.ishares.com/us/products/239505/ishares-u-s-consumer-staples-etf",
    "IYM": "https://www.ishares.com/us/products/239503/ishares-u-s-basic-materials-etf",
    "IYR": "https://www.ishares.com/us/products/239520/ishares-u-s-real-estate-etf",
    "IYT": "https://www.ishares.com/us/products/239501/ishares-u-s-transportation-etf",
    "IYY": "https://www.ishares.com/us/products/239513/ishares-dow-jones-u-s-etf",
    "IYZ": "https://www.ishares.com/us/products/239523/ishares-u-s-telecommunications-etf",
    "IXG": "https://www.ishares.com/us/products/239742/ishares-global-financials-etf",
    "IXJ": "https://www.ishares.com/us/products/239744/ishares-global-healthcare-etf",
    "IXP": "https://www.ishares.com/us/products/239751/ishares-global-comm-services-etf",
}

# 2026-07 最小改動：iShares 頁面的「Data Download Excel」已改走 BlackRock fundDownload API。
# 舊的 1467271812596.ajax CSV/XLS 容易回 HTML/DOCTYPE，導致找不到 holdings 表頭；
# 因此新增這個官方來源作為 SOXX holdings 第一優先。
ISHARES_HOLDINGS_DOWNLOAD_API_URLS = {
    # 新增 BAI：iShares A.I. Innovation and Tech Active ETF
    # 即使不手動列出，程式也會從 ISHARES_PAGE_URLS 的 /products/339081 自動產生 fundDownload URL；
    # 這裡明列可讓 BAI 與 SOXX 一樣優先走 BlackRock 官方 Data Download Excel。
    "BAI": [
        "https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appSubType=ISHARES&appType=PRODUCT_PAGE&component=fundDownload&locale=en_US&portfolioId=339081&targetSite=us-ishares&userType=individual",
        "https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appSubType=ISHARES&appType=PRODUCT_PAGE&component=fundDownload&locale=en_US&portfolioId=339081&targetSite=us-blackrock&userType=individual",
    ],
    "SOXX": [
        "https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appSubType=ISHARES&appType=PRODUCT_PAGE&component=fundDownload&locale=en_US&portfolioId=239705&targetSite=us-ishares&userType=individual",
        "https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appSubType=ISHARES&appType=PRODUCT_PAGE&component=fundDownload&locale=en_US&portfolioId=239705&targetSite=us-blackrock&userType=individual",
    ],
}

# v3.6 最小改動：新增 iShares holdings JSON 端點。
# 這是產品頁 Holdings 表格常用的 AJAX 資料來源，比 CSV/XLS 下載檔更不容易被 HTML/DOCTYPE 擋住。
# 先放 canonical slug，再保留舊 slug 與 blackrock 網域 fallback。
ISHARES_HOLDINGS_JSON_URLS = {
    "SOXX": [
        "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?tab=all&fileType=json",
        "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=json&tab=all",
        "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=json&dataType=fund",
        "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf/1467271812596.ajax?tab=all&fileType=json",
        "https://www.blackrock.com/us/individual/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?tab=all&fileType=json",
    ],
}

ISHARES_HOLDINGS_CSV_URLS = {
    "SOXX": [
        "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf/1467271812596.ajax?fileType=csv&fileName=SOXX_holdings&dataType=fund",
        "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=csv&fileName=SOXX_holdings&dataType=fund",
        "https://www.blackrock.com/us/individual/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=csv&fileName=SOXX_holdings&dataType=fund",
    ],
}

ISHARES_HOLDINGS_XLS_URLS = {
    "SOXX": [
        "https://www.ishares.com/us/products/239705/ishares-semiconductor-etf/1467271812596.ajax?fileType=xls&fileName=SOXX_holdings&dataType=fund",
        "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=xls&fileName=SOXX_holdings&dataType=fund",
        "https://www.blackrock.com/us/individual/products/239705/ishares-phlx-semiconductor-etf/1467271812596.ajax?fileType=xls&fileName=SOXX_holdings&dataType=fund",
    ],
}

# ============================================================
# 2. 共用工具
# ============================================================

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9,zh-TW;q=0.8,zh;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,*/*;q=0.8",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
})


def display_title(title):
    print(f"## {title}")


def display_note(text):
    print(f"> {text}")


def clean_text(x):
    if x is None or pd.isna(x):
        return ""
    s = str(x).replace("\xa0", " ").replace("\u3000", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def to_number(x):
    if x is None or pd.isna(x):
        return pd.NA
    s = str(x).strip()
    if s == "":
        return pd.NA
    s = s.replace(",", "").replace("$", "").replace("%", "")
    s = s.replace("－", "-").replace("–", "-").replace("—", "-").replace("+", "")
    s = re.sub(r"[^0-9\.\-]", "", s)
    if s in ["", "-", ".", "-."]:
        return pd.NA
    try:
        return float(s)
    except Exception:
        return pd.NA


def safe_float(x):
    v = to_number(x)
    if pd.isna(v):
        return pd.NA
    return float(v)


def parse_pct(x):
    """
    解析 holdings 權重欄位，統一回傳「百分點」數值。

    最小修正重點：
    SSGA holdings XLSX 的 Weight 欄位雖然沒有 % 符號，但已經是百分點，
    例如 1.387017 代表 1.387017%，不是 138.7017%。
    因此這裡不再用 abs(v) <= 1.5 就自動乘 100，避免 APH/WDC 這類權重被放大 100 倍。
    """
    if x is None or pd.isna(x):
        return pd.NA
    s = str(x)
    v = to_number(s)
    if pd.isna(v):
        return pd.NA
    return float(v)


def parse_pct_decimal_fraction(x):
    """
    只有遇到明確以 0.12 表示 12% 的來源時才使用。
    目前 SPDR / Tema holdings 預設不使用此函式。
    """
    if x is None or pd.isna(x):
        return pd.NA
    s = str(x)
    v = to_number(s)
    if pd.isna(v):
        return pd.NA
    v = float(v)
    if "%" not in s and abs(v) <= 1.5:
        return v * 100
    return v


def scaled_number(num, unit=""):
    v = to_number(num)
    if pd.isna(v):
        return pd.NA
    unit = clean_text(unit).upper()
    scale = 1
    if unit == "K":
        scale = 1_000
    elif unit == "M":
        scale = 1_000_000
    elif unit == "B":
        scale = 1_000_000_000
    return float(v) * scale


def parse_any_date_to_yyyymmdd(s):
    s = clean_text(s)
    if not s:
        return None

    # YYYYMMDD
    m = re.search(r"(20\d{2})(\d{2})(\d{2})", s)
    if m:
        y, mo, da = map(int, m.groups())
        return f"{y:04d}{mo:02d}{da:02d}"

    # YYYY/MM/DD or YYYY-MM-DD
    m = re.search(r"(20\d{2})[/-](\d{1,2})[/-](\d{1,2})", s)
    if m:
        y, mo, da = map(int, m.groups())
        return f"{y:04d}{mo:02d}{da:02d}"

    # English date, e.g. Jun 25 2026
    try:
        d = dtparser.parse(s, fuzzy=True).date()
        if 1990 <= d.year <= 2100:
            return d.strftime("%Y%m%d")
    except Exception:
        pass

    return None


def yyyymmdd_to_iso(d):
    d = parse_any_date_to_yyyymmdd(d)
    if not d:
        return ""
    return f"{d[:4]}/{d[4:6]}/{d[6:]}"


def normalize_date_input(s, default_today=False):
    if default_today and not clean_text(s):
        return TODAY.strftime("%Y%m%d")
    d = parse_any_date_to_yyyymmdd(s)
    if not d:
        raise ValueError(f"日期格式無法辨識：{s}，請輸入 YYYYMMDD 或 YYYY/MM/DD")
    return d


def http_get(url, params=None, timeout=30, retries=3):
    last_err = None
    for i in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            if not r.encoding or r.encoding.lower() in ["iso-8859-1", "ascii"]:
                r.encoding = r.apparent_encoding
            return r
        except Exception as e:
            last_err = e
            time.sleep(0.8 + i * 0.8)
    raise RuntimeError(f"HTTP 讀取失敗：{url}，err={last_err}")


def ensure_output_dir():
    output_dir = LOCAL_OUTPUT_DIR
    if USE_GOOGLE_DRIVE and os.path.exists("/content"):
        try:
            from google.colab import drive
            drive.mount("/content/drive")
            output_dir = DRIVE_OUTPUT_DIR
        except Exception as e:
            print(f"[warn] Google Drive 掛載失敗，改存本機 /content：{e}")
            output_dir = LOCAL_OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def remove_split_leveraged_snapshot_files(output_dir):
    """刪除舊版 TradR／Direxion 分開 CSV；合併快照不受影響。"""
    prefixes = (
        "tradr_leveraged_etf_meta_",
        "direxion_leveraged_etf_meta_",
    )
    removed = []
    for filename in os.listdir(output_dir):
        if not filename.lower().endswith(".csv"):
            continue
        if not filename.startswith(prefixes):
            continue
        path = os.path.join(output_dir, filename)
        if not os.path.isfile(path):
            continue
        try:
            os.remove(path)
            removed.append(path)
        except Exception as e:
            print(f"[warn] 無法刪除舊分開槓桿 ETF 快照：{path}；{e}")
    return removed


def parse_ticker_list(s):
    tickers = []
    for x in re.split(r"[,，\s]+", clean_text(s).upper()):
        if x and x not in tickers:
            tickers.append(x)
    if not tickers:
        raise ValueError("ETF 清單不可空白，例如：XLK,XSD,XNTK,XSW")
    return tickers


def holdings_xlsx_url(ticker):
    return f"https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{ticker.lower()}.xlsx"


def fund_page_url(ticker):
    ticker = clean_text(ticker).upper()
    slug = SSGA_PAGE_SLUGS.get(ticker)
    if not slug:
        return None
    return f"https://www.ssga.com/us/en/intermediary/etfs/{slug}"

# ============================================================
# 3. 解析 SSGA holdings daily XLSX
# ============================================================


def _dedupe_columns(cols):
    out = []
    seen = {}
    for c in cols:
        c = clean_text(c)
        if not c or c.lower() == "nan":
            c = "unnamed"
        base = c
        n = seen.get(base, 0)
        if n > 0:
            c = f"{base}_{n}"
        seen[base] = n + 1
        out.append(c)
    return out


def _find_holdings_header_row(raw):
    max_scan = min(len(raw), 60)
    for idx in range(max_scan):
        cells = [clean_text(x).lower() for x in raw.iloc[idx].tolist()]
        joined = " ".join(cells)
        has_name = any(c in ["name", "security name", "holding name"] or "security name" in c for c in cells)
        has_ticker = any("ticker" in c or "symbol" in c for c in cells)
        has_weight = "weight" in joined
        has_shares = "shares" in joined or "shares held" in joined
        if has_name and (has_ticker or has_weight or has_shares):
            return idx
    raise RuntimeError("找不到 holdings XLSX 表頭列，可能 SSGA XLSX 格式改版。")


def _extract_holding_asof(raw):
    """
    從 SSGA holdings daily XLSX 內部解析 Holdings 日期。

    這裡刻意支援 SSGA 常見格式：
    - 同一格：Holdings: As of 25-Jun-2026
    - 分兩格：Holdings:    As of 25-Jun-2026
    - 其他 as of Jun 25 2026 / 2026-06-25
    """
    texts = []
    rows_joined = []

    for i in range(min(len(raw), 40)):
        row_texts = []
        for v in raw.iloc[i].tolist():
            s = clean_text(v)
            if s:
                texts.append(s)
                row_texts.append(s)
        if row_texts:
            rows_joined.append(" ".join(row_texts))

    joined = " ".join(texts)

    # 優先抓「Holdings: As of 25-Jun-2026」這種明確來自 XLSX 內容的日期。
    # 注意 SSGA 有時日期是 25-Jun-2026，有時是 Jun 25 2026。
    patterns = [
        r"holdings\s*:?\s*as\s+of\s+([0-9]{1,2}[-/][A-Za-z]{3,9}[-/]20\d{2})",
        r"holdings\s*:?\s*as\s+of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})",
        r"holdings\s*:?\s*as\s+of\s+(20\d{2}[/-]\d{1,2}[/-]\d{1,2})",
        r"as\s+of\s+([0-9]{1,2}[-/][A-Za-z]{3,9}[-/]20\d{2})",
        r"as\s+of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})",
        r"(20\d{2}[/-]\d{1,2}[/-]\d{1,2})",
    ]

    # 先逐列找，避免頁面其他 disclaimer 的日期干擾。
    for line in rows_joined + [joined]:
        for p in patterns:
            m = re.search(p, line, flags=re.I)
            if m:
                d = parse_any_date_to_yyyymmdd(m.group(1))
                if d:
                    return yyyymmdd_to_iso(d)

    return ""


def _map_holding_columns(df):
    mapping = {}
    for c in df.columns:
        raw = clean_text(c)
        low = raw.lower()
        norm = re.sub(r"[^a-z0-9]+", "", low)

        if norm in ["ticker", "symbol", "localticker"] or ("ticker" in norm and "fund" not in norm):
            mapping[c] = "ticker"
        elif norm in ["name", "securityname", "holdingname", "companyname"] or ("name" in norm and "fund" not in norm):
            mapping[c] = "name"
        elif "sharesheld" in norm or norm in ["shares", "quantity", "sharesparvalue"]:
            mapping[c] = "shares_held"
        elif "marketvalue" in norm or "marketval" in norm or norm in ["mktvalue", "notionalvalue"]:
            mapping[c] = "market_value_usd"
        elif "weight" in norm or norm in ["fundpercent", "fundweight"]:
            mapping[c] = "weight_pct"
        elif "cusip" in norm:
            mapping[c] = "cusip"
        elif "isin" in norm:
            mapping[c] = "isin"
        elif "sedol" in norm:
            mapping[c] = "sedol"
        elif "sector" in norm and "subsector" not in norm:
            mapping[c] = "sector"
        elif "industry" in norm or "subindustry" in norm:
            mapping[c] = "industry"
        elif "assetclass" in norm:
            mapping[c] = "asset_class"

    return mapping


def fetch_spdr_holdings(ticker, save_raw_dir=None):
    ticker = clean_text(ticker).upper()
    url = holdings_xlsx_url(ticker)
    r = http_get(url, timeout=40, retries=3)
    content = r.content

    if SAVE_RAW_XLSX and save_raw_dir:
        raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}.xlsx")
        with open(raw_path, "wb") as f:
            f.write(content)

    raw = pd.read_excel(io.BytesIO(content), header=None, engine="openpyxl")
    holding_asof = _extract_holding_asof(raw)
    header_idx = _find_holdings_header_row(raw)

    header = _dedupe_columns(raw.iloc[header_idx].tolist())
    df = raw.iloc[header_idx + 1:].copy()
    df.columns = header
    df = df.dropna(how="all").reset_index(drop=True)

    # 移除頁尾/聲明文字列
    joined_row = df.astype(str).apply(lambda r: " ".join([clean_text(x) for x in r.tolist()]), axis=1)
    bad_mask = joined_row.str.contains(
        r"portfolio holdings|subject to change|not be considered|state street|ssga|source:",
        case=False,
        na=False,
    )
    df = df[~bad_mask].copy()

    colmap = _map_holding_columns(df)
    df = df.rename(columns=colmap)

    std_cols = [
        "ticker", "name", "shares_held", "weight_pct", "market_value_usd",
        "cusip", "isin", "sedol", "sector", "industry", "asset_class",
    ]
    out = pd.DataFrame()
    for c in std_cols:
        if c in df.columns:
            out[c] = df[c]
        else:
            out[c] = pd.NA

    out["ticker"] = out["ticker"].apply(lambda x: clean_text(x).upper())
    out["name"] = out["name"].apply(clean_text)
    for c in ["cusip", "isin", "sedol", "sector", "industry", "asset_class"]:
        out[c] = out[c].apply(clean_text)

    out["shares_held"] = out["shares_held"].apply(safe_float)
    out["weight_pct"] = out["weight_pct"].apply(parse_pct)
    out["market_value_usd"] = out["market_value_usd"].apply(safe_float)

    # 空白列移除：至少要有 name/ticker/cusip/isin 其中之一
    identity_text = (
        out["ticker"].fillna("").astype(str) + " " +
        out["name"].fillna("").astype(str) + " " +
        out["cusip"].fillna("").astype(str) + " " +
        out["isin"].fillna("").astype(str)
    ).str.strip()
    out = out[identity_text != ""].copy()

    out.insert(0, "etf", ticker)
    out.insert(1, "holding_asof", holding_asof)
    out["holding_source"] = "ssga_holdings_daily_xlsx"
    out["source_url"] = url
    out["fetched_at_taipei"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")

    return out.reset_index(drop=True)

# ============================================================
# 4. 解析 SSGA ETF meta：NAV / Shares Outstanding / AUM
# ============================================================


def fetch_spdr_meta(ticker):
    ticker = clean_text(ticker).upper()
    page_url = fund_page_url(ticker)

    row = {
        "etf": ticker,
        "meta_asof": "",
        "fund_name": "",
        "nav": pd.NA,
        "shares_outstanding": pd.NA,
        "aum_usd": pd.NA,
        "net_cash_usd": pd.NA,
        "meta_source": "ssga_page",
        "shares_outstanding_source": "ssga_page",
        "source_url": page_url or "",
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "note": "",
    }

    if not page_url:
        row["meta_source"] = "missing_page_slug"
        row["shares_outstanding_source"] = "missing_page_slug"
        row["note"] = "未在 SSGA_PAGE_SLUGS 設定 fund page slug，只保存 holdings；如需 ETF 股數，請補 slug。"
        return pd.DataFrame([row])

    try:
        r = http_get(page_url, timeout=30, retries=3)
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text(" ")
        text = re.sub(r"\s+", " ", text)

        h1 = soup.find("h1")
        if h1:
            row["fund_name"] = clean_text(h1.get_text(" "))

        # 優先擷取 Fund Net Asset Value 區段，避免抓到頁面其他 NAV 說明
        sec = text
        m_sec = re.search(r"Fund Net Asset Value as of\s+(.+?)(Morningstar Rating|Fund Performance|Top Holdings|$)", text, flags=re.I)
        if m_sec:
            sec = m_sec.group(0)

        m_date = re.search(r"Fund Net Asset Value as of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})", text, flags=re.I)
        if not m_date:
            m_date = re.search(r"NAV\s+\$?[0-9,.]+\s+as of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})", text, flags=re.I)
        if m_date:
            d = parse_any_date_to_yyyymmdd(m_date.group(1))
            row["meta_asof"] = yyyymmdd_to_iso(d) if d else m_date.group(1)

        m_nav = re.search(r"NAV\s+NAV\s+.*?\$\s*([0-9,.]+)", sec, flags=re.I)
        if not m_nav:
            m_nav = re.search(r"NAV\s+\$\s*([0-9,.]+)", sec, flags=re.I)
        if m_nav:
            row["nav"] = safe_float(m_nav.group(1))

        m_so = re.search(r"Shares Outstanding\s+([0-9,.]+)\s*([KMB]?)", sec, flags=re.I)
        if m_so:
            row["shares_outstanding"] = scaled_number(m_so.group(1), m_so.group(2))

        m_aum = re.search(r"Assets Under Management\s+\$?\s*([0-9,.]+)\s*([KMB]?)", sec, flags=re.I)
        if m_aum:
            row["aum_usd"] = scaled_number(m_aum.group(1), m_aum.group(2))

        m_cash = re.search(r"Net Cash Amount\s+\$?\s*([0-9,.]+)\s*([KMB]?)", text, flags=re.I)
        if m_cash:
            row["net_cash_usd"] = scaled_number(m_cash.group(1), m_cash.group(2))

        # 如果頁面沒有直接抓到 Shares Outstanding，才用 AUM / NAV 反推，並明確標記來源
        if pd.isna(row["shares_outstanding"]) and not pd.isna(row["aum_usd"]) and not pd.isna(row["nav"]) and float(row["nav"]) != 0:
            row["shares_outstanding"] = float(row["aum_usd"]) / float(row["nav"])
            row["shares_outstanding_source"] = "derived_aum_div_nav"
            row["note"] = "頁面未解析到 Shares Outstanding，使用 AUM / NAV 反推。"

        return pd.DataFrame([row])

    except Exception as e:
        row["meta_source"] = "ssga_page_error"
        row["shares_outstanding_source"] = "ssga_page_error"
        row["note"] = str(e)
        return pd.DataFrame([row])


# ============================================================
# 4B. 最小改動新增：解析 Tema ETF holdings / meta
# ============================================================


def etf_provider(ticker):
    ticker = clean_text(ticker).upper()
    return ETF_PROVIDER.get(ticker, "ssga")


def tema_page_url(ticker):
    return TEMA_PAGE_URLS.get(clean_text(ticker).upper())


def tema_holdings_csv_url(ticker, add_cache_buster=True):
    ticker = clean_text(ticker).upper()
    url = TEMA_HOLDINGS_CSV_URLS.get(ticker)
    if not url:
        return None
    if add_cache_buster:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}temaHoldingsCacheBuster={int(time.time() * 1000)}"
    return url


def tema_holdings_xlsx_url(ticker):
    return TEMA_HOLDINGS_XLSX_URLS.get(clean_text(ticker).upper())


def fetch_etf_holdings(ticker, save_raw_dir=None):
    """依 ETF_PROVIDER 分派 holdings 抓取。"""
    ticker = clean_text(ticker).upper()
    provider = etf_provider(ticker)
    import four_etfs
    if ticker in four_etfs.TICKERS:
        return four_etfs.fetch_holdings(ticker, http_get)
    if provider in {"firsttrust", "amplify", "globalx"}:
        import cybersecurity
        return cybersecurity.fetch_holdings(ticker, http_get)
    if provider == "tema":
        return fetch_tema_holdings(ticker, save_raw_dir=save_raw_dir)
    if provider == "roundhill":
        return fetch_roundhill_holdings(ticker, save_raw_dir=save_raw_dir)
    if provider == "vaneck":
        return fetch_vaneck_holdings(ticker, save_raw_dir=save_raw_dir)
    if provider == "ishares":
        from ishares_sector import TICKERS, fetch_holdings
        if ticker in TICKERS:return fetch_holdings(ticker)
        return fetch_ishares_holdings(ticker, save_raw_dir=save_raw_dir)
    return fetch_spdr_holdings(ticker, save_raw_dir=save_raw_dir)


def fetch_etf_meta(ticker):
    """依 ETF_PROVIDER 分派 meta 抓取。"""
    ticker = clean_text(ticker).upper()
    provider = etf_provider(ticker)
    import four_etfs
    if ticker in four_etfs.TICKERS:
        return four_etfs.fetch_meta(ticker, http_get)
    if provider in {"firsttrust", "amplify", "globalx"}:
        import cybersecurity
        return cybersecurity.fetch_meta(ticker, http_get)
    if provider == "tema":
        return fetch_tema_meta(ticker)
    if provider == "roundhill":
        return fetch_roundhill_meta(ticker)
    if provider == "vaneck":
        return fetch_vaneck_meta(ticker)
    if provider == "ishares":
        from ishares_sector import TICKERS, fetch_meta
        if ticker in TICKERS:return fetch_meta(ticker)
        return fetch_ishares_meta(ticker)
    return fetch_spdr_meta(ticker)


def _extract_asof_from_text(text, prefer_latest=True):
    """從頁面或 CSV 文字中抓 As of 日期；prefer_latest=True 時取最大日期。"""
    text = clean_text(text)
    if not text:
        return ""

    candidates = []
    patterns = [
        r"as\s+of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})",
        r"as\s+of\s+([0-9]{1,2}[-/][A-Za-z]{3,9}[-/]20\d{2})",
        r"as\s+of\s+(20\d{2}[/-]\d{1,2}[/-]\d{1,2})",
        r"(20\d{2}[/-]\d{1,2}[/-]\d{1,2})",
    ]
    for p in patterns:
        for m in re.finditer(p, text, flags=re.I):
            d = parse_any_date_to_yyyymmdd(m.group(1))
            if d:
                candidates.append(d)
    if not candidates:
        return ""
    d = sorted(set(candidates))[-1] if prefer_latest else candidates[0]
    return yyyymmdd_to_iso(d)


def _read_csv_flexible(content):
    """
    用多種 encoding / CSV 參數讀取 holdings CSV。

    v3.2 修正重點：
    - iShares 下載 CSV 偶爾含不完整引號，pandas 會出現「',' expected after '"'」。
      因此正常解析失敗時，改用 on_bad_lines='skip' 與 QUOTE_NONE 保底。
    - Tema / iShares 檔案前面常有說明列，仍維持 header=None，後面由 header-row finder 自動找表頭。
    """
    errors = []
    for enc in ["utf-8-sig", "utf-8", "latin1"]:
        txt = content.decode(enc, errors="replace")
        attempts = [
            {"engine": "python"},
            {"engine": "python", "on_bad_lines": "skip"},
            {"engine": "python", "quoting": csv.QUOTE_NONE, "on_bad_lines": "skip"},
        ]
        for kwargs in attempts:
            try:
                raw = pd.read_csv(io.StringIO(txt), header=None, dtype=str, **kwargs)
                if raw is not None and not raw.empty:
                    return raw, txt
            except Exception as e:
                errors.append(f"{enc}/{kwargs}: {e}")

    raise RuntimeError("CSV 解析失敗：" + "；".join(errors[-3:]))


def _find_generic_holdings_header_row(raw):
    max_scan = min(len(raw), 80)
    for idx in range(max_scan):
        cells = [clean_text(x).lower() for x in raw.iloc[idx].tolist()]
        joined = " ".join(cells)
        has_name = any(c in ["name", "company", "security name", "holding name"] or "security name" in c or "company" in c for c in cells)
        has_ticker = any("ticker" in c or "symbol" in c for c in cells)
        has_weight = (
            "weight" in joined
            or "% of nav" in joined
            or "% nav" in joined
            or "% of net assets" in joined
            or "% net assets" in joined
            or "net assets" in joined
            or "percent" in joined
        )
        has_shares = "shares" in joined or "quantity" in joined
        has_value = "market value" in joined or "mkt value" in joined
        if has_name and (has_ticker or has_weight or has_shares or has_value):
            return idx
    # 有些 Tema CSV 很乾淨，第一列就是 Company / % of Nav
    for idx in range(max_scan):
        cells = [clean_text(x).lower() for x in raw.iloc[idx].tolist()]
        joined = " ".join(cells)
        if "company" in joined and ("%" in joined or "nav" in joined or "net assets" in joined):
            return idx
    raise RuntimeError("找不到 holdings CSV 表頭列，可能 Tema CSV 格式改版。")


def _map_tema_holding_columns(df):
    mapping = {}
    for c in df.columns:
        raw = clean_text(c)
        low = raw.lower()
        norm = re.sub(r"[^a-z0-9%]+", "", low)

        if (
            norm in ["ticker", "symbol", "localsymbol", "localticker", "issuerticker"]
            or "issuerticker" in norm
            or ("ticker" in norm and "fund" not in norm)
        ):
            mapping[c] = "ticker"
        elif norm in ["name", "company", "securityname", "holdingname", "companyname"] or "securityname" in norm or norm == "issuer":
            mapping[c] = "name"
        elif "shares" in norm or norm in ["quantity", "sharesheld", "shareparvalue"]:
            mapping[c] = "shares_held"
        elif "marketvalue" in norm or "mktvalue" in norm or "valueusd" in norm or norm in ["notionalvalue"]:
            mapping[c] = "market_value_usd"
        elif (
            "weight" in norm
            or "%ofnav" in norm
            or "percentofnav" in norm
            or "%ofnetassets" in norm
            or "percentofnetassets" in norm
            or "percentageofnetassets" in norm
            or "netassets" in norm
            or norm in ["%nav", "%netassets", "ofnetassets"]
        ):
            mapping[c] = "weight_pct"
        elif "cusip" in norm:
            mapping[c] = "cusip"
        elif "isin" in norm:
            mapping[c] = "isin"
        elif "sedol" in norm:
            mapping[c] = "sedol"
        elif "sector" in norm and "subsector" not in norm:
            mapping[c] = "sector"
        elif "industry" in norm or "subindustry" in norm:
            mapping[c] = "industry"
        elif "assetclass" in norm or norm == "assettype":
            mapping[c] = "asset_class"
        elif "country" in norm or "location" in norm:
            mapping[c] = "country"
        elif norm in ["currency", "curr"]:
            mapping[c] = "currency"
    return mapping


def _blank_to_na_value(x):
    sx = clean_text(x)
    if sx == "" or sx.lower() in ["nan", "none", "<na>", "null", "--", "-"]:
        return pd.NA
    return x


def _coalesced_col(df, col):
    """
    v3.2 防呆：rename 後可能有多個欄位都叫 ticker / market_value_usd / weight_pct。
    pandas 在 duplicate column name 時 df[col] 會回傳 DataFrame，直接指定到 out[col]
    就會出現「Cannot set a DataFrame with multiple columns to the single column ...」。
    這裡改成逐列取第一個非空值。
    """
    if col not in df.columns:
        return pd.Series([pd.NA] * len(df), index=df.index)
    sub = df.loc[:, df.columns == col]
    if sub.shape[1] == 1:
        return sub.iloc[:, 0]
    sub = sub.applymap(_blank_to_na_value)
    return sub.bfill(axis=1).iloc[:, 0]


def _normalize_external_weight_pct(series, source_name=""):
    """
    權重統一回傳「百分點」。
    SSGA 本來就是 13.24 = 13.24%，不可自動乘 100；
    但 Tema / VanEck / iShares 有些下載檔用 0.1728 表示 17.28%。
    因此只對外部來源做判斷：若整體合計看起來接近 1，轉成百分點。
    """
    out = series.apply(parse_pct)
    src = clean_text(source_name).lower()
    if not any(k in src for k in ["tema", "vaneck", "ishares"]):
        return out
    vals = pd.to_numeric(out, errors="coerce").dropna()
    if vals.empty:
        return out
    total = float(vals.sum())
    max_abs = float(vals.abs().max())
    # 典型 decimal fraction：Top holdings 加總約 1.0，單一權重不超過 1。
    # 若只有 Top10 fallback，合計可能 0.7~0.9；一樣需要乘 100。
    if max_abs <= 1.5 and 0.05 <= total <= 1.5:
        return out.apply(lambda x: float(x) * 100 if not pd.isna(x) else pd.NA)
    return out


def _standardize_tema_holdings_df(df, ticker, holding_asof, source_url, source_name):
    # 保留原始欄名方便 debug；v3 修正 Tema "% of Net Assets" -> weight_pct。
    raw_columns = [clean_text(c) for c in df.columns]
    colmap = _map_tema_holding_columns(df)
    df = df.rename(columns=colmap)

    # 防呆：若欄位 mapping 仍未抓到 weight_pct，再用原始欄名掃一次常見權重欄。
    if "weight_pct" not in df.columns:
        for c in df.columns:
            raw = clean_text(c).lower()
            if (
                "% of net assets" in raw
                or "percent of net assets" in raw
                or "percentage of net assets" in raw
                or "% net assets" in raw
                or "% of nav" in raw
                or "weight" in raw
            ):
                df = df.rename(columns={c: "weight_pct"})
                break

    std_cols = [
        "ticker", "name", "shares_held", "weight_pct", "market_value_usd",
        "cusip", "isin", "sedol", "sector", "industry", "asset_class",
        "country", "currency",
    ]
    out = pd.DataFrame(index=df.index)
    for c in std_cols:
        out[c] = _coalesced_col(df, c)

    out["ticker"] = out["ticker"].apply(lambda x: clean_text(x).upper())
    out["name"] = out["name"].apply(clean_text)
    for c in ["cusip", "isin", "sedol", "sector", "industry", "asset_class", "country", "currency"]:
        out[c] = out[c].apply(clean_text)

    out["shares_held"] = out["shares_held"].apply(safe_float)
    out["weight_pct"] = _normalize_external_weight_pct(out["weight_pct"], source_name)
    out["market_value_usd"] = out["market_value_usd"].apply(safe_float)

    identity_text = (
        out["ticker"].fillna("").astype(str) + " " +
        out["name"].fillna("").astype(str) + " " +
        out["cusip"].fillna("").astype(str) + " " +
        out["isin"].fillna("").astype(str)
    ).str.strip()
    out = out[identity_text != ""].copy()

    # 移除可能的 disclaimer / subtotal 列
    bad = (
        out["name"].astype(str).str.contains(r"portfolio holdings|subject to change|download|total|source:", case=False, na=False) |
        out["ticker"].astype(str).str.contains(r"portfolio holdings|subject to change|download|source:", case=False, na=False)
    )
    out = out[~bad].copy()

    out.insert(0, "etf", ticker)
    out.insert(1, "holding_asof", holding_asof)
    out["holding_source"] = source_name
    out["source_url"] = source_url
    out["fetched_at_taipei"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    out["raw_columns"] = " | ".join(raw_columns)

    # v3 防呆：Tema DISK/LAZR 正常應可從 "% of Net Assets" 取得 weight_pct。
    if len(out) > 0 and "weight_pct" in out.columns and out["weight_pct"].notna().sum() == 0:
        out["note"] = (
            "未解析到 weight_pct；請檢查 raw_columns 是否含 % of Net Assets / % of NAV / Weight。"
        )

    return out.reset_index(drop=True)


def _parse_tema_holdings_csv(content, ticker, source_url):
    raw, txt = _read_csv_flexible(content)
    holding_asof = _extract_asof_from_text(txt, prefer_latest=True)
    header_idx = _find_generic_holdings_header_row(raw)
    header = _dedupe_columns(raw.iloc[header_idx].tolist())
    df = raw.iloc[header_idx + 1:].copy()
    df.columns = header
    df = df.dropna(how="all").reset_index(drop=True)
    return _standardize_tema_holdings_df(df, ticker, holding_asof, source_url, "tema_holdings_csv")


def _parse_tema_holdings_xlsx(content, ticker, source_url):
    raw = pd.read_excel(io.BytesIO(content), header=None, engine="openpyxl")
    all_text = " ".join(clean_text(x) for x in raw.astype(str).values.flatten().tolist())
    holding_asof = _extract_asof_from_text(all_text, prefer_latest=True)
    header_idx = _find_generic_holdings_header_row(raw)
    header = _dedupe_columns(raw.iloc[header_idx].tolist())
    df = raw.iloc[header_idx + 1:].copy()
    df.columns = header
    df = df.dropna(how="all").reset_index(drop=True)
    return _standardize_tema_holdings_df(df, ticker, holding_asof, source_url, "tema_holdings_xlsx")


def _parse_tema_top10_from_page(ticker, page_url):
    """CSV / XLSX 都失敗時的保底：只抓頁面 Top 10，沒有 shares_held。"""
    r = http_get(page_url, timeout=30, retries=3)
    soup = BeautifulSoup(r.text, "html.parser")
    lines = [clean_text(x) for x in soup.get_text("\n").splitlines() if clean_text(x)]
    start = None
    for i, line in enumerate(lines):
        if line.lower() == "top 10 holdings" or "top 10 holdings" in line.lower():
            start = i
            break
    if start is None:
        raise RuntimeError("Tema 頁面 fallback 找不到 Top 10 Holdings 區段。")
    holding_asof = _tema_section_asof(" ".join(lines[start:start + 4]))

    # 從 Company / % of Net Assets 或 % of Nav 後面開始，直到 Download Holdings / Country Breakdown
    rows = []
    i = start
    while i < len(lines) and lines[i].lower() != "company":
        i += 1
    if i < len(lines) and lines[i].lower() == "company":
        i += 1
    if i < len(lines) and "%" in lines[i].lower():
        i += 1

    while i + 1 < len(lines):
        name = lines[i]
        wt = lines[i + 1]
        if "download holdings" in name.lower() or "country breakdown" in name.lower() or "industry breakdown" in name.lower():
            break
        if re.search(r"[-+]?\d+(\.\d+)?\s*%", wt):
            rows.append({"name": name, "weight_pct": wt})
            i += 2
        else:
            i += 1
        if len(rows) >= 30:  # 避免頁面結構異常時抓太多
            break

    if not rows:
        raise RuntimeError("Tema 頁面 fallback 無法解析 Top 10 Holdings。")

    df = pd.DataFrame(rows)
    return _standardize_tema_holdings_df(df, ticker, holding_asof, page_url, "tema_page_top10_fallback")


def fetch_tema_holdings(ticker, save_raw_dir=None):
    """
    Tema DISK / LAZR holdings。
    優先順序：官方 CSV -> 官方 XLSX -> fund page Top 10 fallback。
    """
    ticker = clean_text(ticker).upper()
    errors = []

    # 1) CSV：Tema 頁面 Download Holdings (CSV)
    for url in [tema_holdings_csv_url(ticker, True), tema_holdings_csv_url(ticker, False)]:
        if not url:
            continue
        try:
            r = http_get(url, timeout=40, retries=3)
            if SAVE_RAW_XLSX and save_raw_dir:
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}.csv")
                with open(raw_path, "wb") as f:
                    f.write(r.content)
            out = _parse_tema_holdings_csv(r.content, ticker, url)
            if len(out) > 0:
                return out
            errors.append(f"{ticker} Tema CSV 無有效持股列：{url}")
        except Exception as e:
            errors.append(f"{ticker} Tema CSV 失敗：{url}；{e}")

    # 2) XLSX：目前 DISK 可能可用、LAZR 可能尚未穩定提供
    xurl = tema_holdings_xlsx_url(ticker)
    if xurl:
        try:
            r = http_get(xurl, timeout=40, retries=2)
            if SAVE_RAW_XLSX and save_raw_dir:
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}.xlsx")
                with open(raw_path, "wb") as f:
                    f.write(r.content)
            out = _parse_tema_holdings_xlsx(r.content, ticker, xurl)
            if len(out) > 0:
                return out
            errors.append(f"{ticker} Tema XLSX 無有效持股列：{xurl}")
        except Exception as e:
            errors.append(f"{ticker} Tema XLSX 失敗：{xurl}；{e}")

    # 3) 頁面 Top 10 fallback：可以讓報告至少有權重變化，但沒有完整股數。
    purl = tema_page_url(ticker)
    if purl:
        try:
            out = _parse_tema_top10_from_page(ticker, purl)
            out["note"] = "CSV/XLSX 無法讀取，使用 Tema fund page Top 10 fallback；shares_held 可能為空。"
            return out
        except Exception as e:
            errors.append(f"{ticker} Tema page fallback 失敗：{purl}；{e}")

    raise RuntimeError("；".join(errors) if errors else f"{ticker} 找不到 Tema holdings 來源設定。")


def _extract_between(text, label, next_labels=None):
    """從平面文字中抓 label 後面的下一段；用於 Fund Details。"""
    next_labels = next_labels or []
    p = re.escape(label) + r"\s+(.+?)"
    if next_labels:
        p += r"\s+(?:" + "|".join(re.escape(x) for x in next_labels) + r")"
    else:
        p += r"(?:\s{2,}|$)"
    m = re.search(p, text, flags=re.I)
    return clean_text(m.group(1)) if m else ""


def _tema_section_asof(text):
    """Read only an explicit As of date from a bounded official fund section."""
    pattern = r"\bas\s+of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2}|20\d{2}[/-]\d{1,2}[/-]\d{1,2}|\d{1,2}/\d{1,2}/20\d{2})"
    m = re.search(pattern, text, flags=re.I)
    return yyyymmdd_to_iso(m.group(1)) if m else ""


def fetch_tema_meta(ticker):
    ticker = clean_text(ticker).upper()
    page_url = tema_page_url(ticker)

    row = {
        "etf": ticker,
        "meta_asof": "",
        "fund_name": "",
        "nav": pd.NA,
        "shares_outstanding": pd.NA,
        "aum_usd": pd.NA,
        "net_cash_usd": pd.NA,
        "meta_source": "tema_page",
        "shares_outstanding_source": "not_available_on_tema_page",
        "source_url": page_url or "",
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "note": "",
        # 額外保留在 raw sheet，compare_meta 不會受影響
        "provider": "tema",
        "cusip": "",
        "inception_date": "",
        "expense_ratio": "",
        "primary_exchange": "",
        "num_holdings": pd.NA,
    }

    if not page_url:
        row["meta_source"] = "missing_tema_page_url"
        row["note"] = "未在 TEMA_PAGE_URLS 設定 fund page URL。"
        return pd.DataFrame([row])

    try:
        r = http_get(page_url, timeout=30, retries=3)
        soup = BeautifulSoup(r.text, "html.parser")
        text_newline = soup.get_text("\n")
        lines = [clean_text(x) for x in text_newline.splitlines() if clean_text(x)]
        text = clean_text(" ".join(lines))

        h1 = soup.find("h1")
        if h1:
            row["fund_name"] = clean_text(h1.get_text(" "))
        if not row["fund_name"] and ticker in lines:
            try:
                i = lines.index(ticker)
                row["fund_name"] = clean_text(lines[i + 1])
            except Exception:
                pass

        # Scope the date to the displayed NAV and Fund Details, not performance,
        # distribution schedules, inception dates or unrelated page text.
        nav_section = re.search(rf"{re.escape(ticker)}\s+NAV\s*/\s*Market Price(.+?)(Portfolio Manager|Fund Documents|Latest Research|$)", text, flags=re.I)
        fund_section = re.search(r"\bFund Details\b(.+?)(Fund Summary|Portfolio Breakdown|$)", text, flags=re.I)
        nav_asof = _tema_section_asof(nav_section.group(1)) if nav_section else ""
        fund_asof = _tema_section_asof(fund_section.group(1)) if fund_section else ""
        # Holdings downloads can omit dates. The independently labelled
        # official holdings section is evidence for the same-page download.
        holdings_section = re.search(r"Top 10 Holdings(.+?)(Company|Download Holdings|Country Breakdown|$)", text, flags=re.I)
        row["tema_holdings_page_asof"] = _tema_section_asof(holdings_section.group(1)) if holdings_section else ""
        if not nav_asof or not fund_asof or nav_asof != fund_asof:
            row["note"] = f"TEMA NAV/Fund Details dates missing or inconsistent: NAV={nav_asof}, Fund Details={fund_asof}; financial values not accepted."
            row["meta_source"] = "tema_page_date_mismatch"
            return pd.DataFrame([row])
        row["meta_asof"] = nav_asof
        if parse_any_date_to_yyyymmdd(nav_asof) > datetime.now(ZoneInfo("America/New_York")).strftime("%Y%m%d"):
            row["note"] = f"TEMA official source reports future as-of {nav_asof}; downstream date policy will validate or quarantine."

        # Fund Details：Ticker / CUSIP / Inception / Fee / Exchange / # Holdings
        for i, line in enumerate(lines):
            low = line.lower()
            try:
                if low == "cusip":
                    row["cusip"] = lines[i + 1]
                elif low == "inception date":
                    row["inception_date"] = lines[i + 1]
                elif low == "total expense ratio":
                    row["expense_ratio"] = lines[i + 1]
                elif low == "primary exchange":
                    row["primary_exchange"] = lines[i + 1]
                elif low in ["# of holdings", "number of holdings"]:
                    row["num_holdings"] = safe_float(lines[i + 1])
                elif low == "shares outstanding":
                    row["shares_outstanding"] = safe_float(lines[i + 1])
                    row["shares_outstanding_source"] = "tema_page"
            except Exception:
                pass

        # NAV：優先抓頁面下方「<TICKER> NAV / Market Price」附近的 NAV$xx.xx
        nav = pd.NA
        m_nav_sec = re.search(rf"{re.escape(ticker)}\s+NAV\s*/\s*Market Price(.+?)(Portfolio Manager|Fund Documents|Latest Research|$)", text, flags=re.I)
        nav_text = m_nav_sec.group(1) if m_nav_sec else text
        m_nav = re.search(r"\bNAV\s*\$\s*([0-9,.]+)", nav_text, flags=re.I)
        if m_nav:
            nav = safe_float(m_nav.group(1))
        row["nav"] = nav

        # AUM / net assets：目前 Tema fund page 不一定明列，保守解析常見字樣。
        m_aum = re.search(r"(?:Net Assets|Assets Under Management|AUM)\s+\$?\s*([0-9,.]+)\s*([KMB]?)", text, flags=re.I)
        if m_aum:
            row["aum_usd"] = scaled_number(m_aum.group(1), m_aum.group(2))

        if pd.isna(row["shares_outstanding"]) and not pd.isna(row["aum_usd"]) and not pd.isna(row["nav"]) and float(row["nav"]) != 0:
            row["shares_outstanding"] = float(row["aum_usd"]) / float(row["nav"])
            row["shares_outstanding_source"] = "derived_aum_div_nav"
            row["note"] = "Tema 頁面未直接提供 Shares Outstanding，使用 AUM / NAV 反推。"
        elif pd.isna(row["shares_outstanding"]):
            row["note"] = "Tema 頁面目前未穩定提供 Shares Outstanding；ETF股數變化欄位可能留空，但持股變化仍會列入報告。"

        return pd.DataFrame([row])

    except Exception as e:
        row["meta_source"] = "tema_page_error"
        row["shares_outstanding_source"] = "tema_page_error"
        row["note"] = str(e)
        return pd.DataFrame([row])


# ============================================================
# 4C. 最小改動新增：VanEck SMH / iShares SOXX holdings / meta
# ============================================================


def vaneck_page_url(ticker):
    return VANECK_PAGE_URLS.get(clean_text(ticker).upper())


def ishares_page_url(ticker):
    return ISHARES_PAGE_URLS.get(clean_text(ticker).upper())


def ishares_product_id(ticker):
    """從 iShares product URL 自動取 portfolioId，讓新增 iShares ETF 時只要補 ISHARES_PAGE_URLS。"""
    url = ishares_page_url(ticker) or ""
    m = re.search(r"/products/(\d+)", url)
    return m.group(1) if m else ""


def ishares_auto_fund_download_urls(ticker):
    """自動產生 BlackRock fundDownload API URL。字典有手動設定時保留手動設定優先。"""
    ticker = clean_text(ticker).upper()
    manual = list(ISHARES_HOLDINGS_DOWNLOAD_API_URLS.get(ticker, []))
    pid = ishares_product_id(ticker)
    auto = []
    if pid:
        for target in ["us-ishares", "us-blackrock"]:
            auto.append(
                "https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document"
                f"?appSubType=ISHARES&appType=PRODUCT_PAGE&component=fundDownload&locale=en_US"
                f"&portfolioId={pid}&targetSite={target}&userType=individual"
            )
    return list(dict.fromkeys(manual + auto))


def ishares_auto_ajax_urls(ticker, file_type="json"):
    """自動產生 iShares legacy/ajax fallback URL。"""
    ticker = clean_text(ticker).upper()
    page = (ishares_page_url(ticker) or "").rstrip("/")
    if not page:
        return []
    if file_type == "json":
        return [
            f"{page}/1467271812596.ajax?tab=all&fileType=json",
            f"{page}/1467271812596.ajax?fileType=json&tab=all",
            f"{page}/1467271812596.ajax?fileType=json&dataType=fund",
        ]
    if file_type == "csv":
        return [f"{page}/1467271812596.ajax?fileType=csv&fileName={ticker}_holdings&dataType=fund"]
    if file_type == "xls":
        return [f"{page}/1467271812596.ajax?fileType=xls&fileName={ticker}_holdings&dataType=fund"]
    return []


def vaneck_holdings_xls_urls(ticker):
    """VanEck 多數產品 holdings 下載路徑固定為 fund page + downloads/holdings/。"""
    ticker = clean_text(ticker).upper()
    manual = list(VANECK_HOLDINGS_XLS_URLS.get(ticker, []))
    purl = (vaneck_page_url(ticker) or "").rstrip("/")
    auto = [f"{purl}/downloads/holdings/"] if purl else []
    return list(dict.fromkeys(manual + auto))


def _decode_text_flexible(content):
    for enc in ["utf-8-sig", "utf-8", "latin1"]:
        try:
            return content.decode(enc, errors="replace")
        except Exception:
            pass
    return str(content[:5000])


def _iter_url_strings(obj):
    """從 BlackRock fundDownload API JSON 中遞迴找可能的下載 URL。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str):
                s = v.strip()
                if s.startswith("http://") or s.startswith("https://"):
                    yield s
                elif s.startswith("/") and ("download" in s.lower() or "document" in s.lower() or "fund" in s.lower()):
                    yield "https://www.blackrock.com" + s
            else:
                yield from _iter_url_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_url_strings(v)


def _looks_like_json(content):
    s = _decode_text_flexible(content[:5000]).lstrip()
    return s.startswith("{") or s.startswith("[")


def _looks_like_html_doc(content):
    s = _decode_text_flexible(content[:5000]).lower().lstrip()
    return s.startswith("<!doctype html") or s.startswith("<html") or "<html" in s[:1000]


def _looks_like_xml_doc(content):
    s = _decode_text_flexible(content[:5000]).lower().lstrip()
    return s.startswith("<?xml") or s.startswith("<workbook") or "<workbook" in s[:1000]


def _short_content_head(content, n=180):
    s = _decode_text_flexible(content[:1000]).replace("\r", " ").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n]


def _http_get_no_raise(url, timeout=45, retries=3, extra_headers=None):
    """給 BlackRock fundDownload API 用：有些環境 status 可能非 2xx 但 body 仍可解析，所以不先 raise。"""
    last_err = None
    for i in range(retries):
        try:
            headers = {}
            if extra_headers:
                headers.update(extra_headers)
            r = SESSION.get(url, timeout=timeout, headers=headers, allow_redirects=True)
            if not r.encoding or r.encoding.lower() in ["iso-8859-1", "ascii"]:
                r.encoding = r.apparent_encoding
            # 只要有內容就交給後續 parser 判斷；沒有內容才視為失敗。
            if r.content:
                return r
            last_err = f"status={r.status_code}, empty body"
        except Exception as e:
            last_err = e
        time.sleep(0.8 + i * 0.8)
    raise RuntimeError(f"HTTP 讀取失敗：{url}，err={last_err}")


def fetch_ishares_fund_download_content(ticker, url):
    """
    讀取 iShares/BlackRock Data Download Excel 官方來源。

    目前 SOXX 產品頁的「Data Download Excel」指向 BlackRock varnish-api get-fund-document。
    API 可能直接回 Excel/HTML-table，也可能先回 JSON 內含真正下載 URL；這裡兩種都支援。
    """
    ticker = clean_text(ticker).upper()
    referer = ishares_page_url(ticker) or "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf"
    headers = {
        "Accept": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel,application/json,text/html,*/*",
        "Referer": referer,
        "Origin": "https://www.ishares.com",
        "X-Requested-With": "XMLHttpRequest",
    }

    # v3.6：先開一次產品頁，讓 SESSION 取得 iShares/BlackRock cookie；某些 Colab 環境直接打 API 會拿到 XML/HTML 錯誤頁。
    try:
        _http_get_no_raise(referer, timeout=30, retries=1, extra_headers={"Accept": "text/html,*/*"})
    except Exception:
        pass

    r = _http_get_no_raise(url, timeout=60, retries=3, extra_headers=headers)
    content = r.content

    # API 若回 JSON，從 JSON 裡找真正的下載 URL 再抓一次。
    if _looks_like_json(content):
        try:
            data = json.loads(_decode_text_flexible(content))
            candidates = []
            for u in _iter_url_strings(data):
                if u not in candidates:
                    candidates.append(u)
            if not candidates:
                raise RuntimeError("fundDownload API JSON 中找不到下載 URL。")
            sub_errors = []
            for u in candidates:
                try:
                    rr = _http_get_no_raise(u, timeout=60, retries=2, extra_headers=headers)
                    if rr.content:
                        return rr.content, u
                except Exception as e:
                    sub_errors.append(f"{u}；{e}")
            raise RuntimeError("JSON 下載 URL 皆失敗：" + "；".join(sub_errors[:3]))
        except Exception as e:
            raise RuntimeError(f"fundDownload API JSON 解析失敗：{e}")

    return content, getattr(r, "url", url)



def _read_xml_spreadsheet_flexible(content):
    """
    讀取 iShares/BlackRock fundDownload 常見的 Excel XML Spreadsheet 2003。

    v3.6 最小修正：
    使用者手動下載的 iShares-Semiconductor-ETF_fund.xls 實際是 XML Spreadsheet 2003，
    且檔內包含 Disclaimers / Holdings / Historical / Performance / Distributions 多個 worksheet。
    真正 SOXX 持股在 Holdings worksheet；若把所有 Row 混在一起，容易解析失敗或把 Historical
    的最新 NAV 日期誤當 holdings_asof。

    另外 BlackRock XML 裡 HRef 參數可能含未 escape 的 &，xml.etree 會報 not well-formed；
    這裡改用 lxml recover=True 解析，再只取 Holdings worksheet。
    """
    txt_full = _decode_text_flexible(content)
    txt_head = txt_full.lstrip().lower()[:5000]
    if "<workbook" not in txt_head and ":workbook" not in txt_head:
        raise RuntimeError("XML 內容不是 Excel Workbook；head=" + _short_content_head(content))

    ns_uri = "urn:schemas-microsoft-com:office:spreadsheet"

    # 1) 優先使用 lxml recover=True，處理 BlackRock XML 中未 escape 的 &。
    root = None
    parse_errors = []
    try:
        from lxml import etree as LET
        parser = LET.XMLParser(recover=True, huge_tree=True)
        root = LET.fromstring(content, parser=parser)
    except Exception as e:
        parse_errors.append(f"lxml-recover: {e}")

    # 2) lxml 不可用時才 fallback xml.etree；但這通常無法處理未 escape 的 &。
    if root is None:
        try:
            root = ET.fromstring(content)
        except Exception as e:
            parse_errors.append(f"ElementTree-bytes: {e}")
            try:
                root = ET.fromstring(txt_full)
            except Exception as e2:
                parse_errors.append(f"ElementTree-text: {e2}")
                raise RuntimeError("Excel XML 解析失敗；" + "；".join(parse_errors[-3:]))

    def _local_name(tag):
        return str(tag).split("}")[-1].split(":")[-1].lower()

    def _attr_ss(el, name):
        for k in [f"{{{ns_uri}}}{name}", f"ss:{name}", name]:
            try:
                if k in el.attrib:
                    return el.attrib.get(k)
            except Exception:
                pass
        # lxml recover 後 namespace attribute 通常會在 {uri}Name；這裡再掃一次 local-name。
        try:
            for k, v in el.attrib.items():
                if str(k).split("}")[-1].split(":")[-1].lower() == name.lower():
                    return v
        except Exception:
            pass
        return None

    def _children_by_local(el, name):
        lname = name.lower()
        return [x for x in list(el) if _local_name(x.tag) == lname]

    def _iter_text(el):
        try:
            return "".join(el.itertext())
        except Exception:
            texts = []
            if getattr(el, "text", None):
                texts.append(el.text)
            for c in list(el):
                texts.append(_iter_text(c))
                if getattr(c, "tail", None):
                    texts.append(c.tail)
            return "".join(texts)

    def _worksheet_to_df(ws):
        # Excel XML 標準結構：Worksheet / Table / Row / Cell / Data。
        tables = _children_by_local(ws, "Table")
        row_parent = tables[0] if tables else ws
        rows_xml = _children_by_local(row_parent, "Row")
        if not rows_xml:
            # 防呆：若中間還有未知層級，退回整個 worksheet 底下所有 Row。
            try:
                rows_xml = [el for el in ws.iter() if _local_name(el.tag) == "row"]
            except Exception:
                rows_xml = []

        table = []
        max_len = 0
        for row in rows_xml:
            vals = []
            cur_col = 1
            cells = _children_by_local(row, "Cell")
            for cell in cells:
                idx_val = _attr_ss(cell, "Index")
                if idx_val:
                    try:
                        idx_int = int(float(idx_val))
                        while cur_col < idx_int:
                            vals.append("")
                            cur_col += 1
                    except Exception:
                        pass

                data_nodes = _children_by_local(cell, "Data")
                if data_nodes:
                    data_text = _iter_text(data_nodes[0])
                else:
                    data_text = _iter_text(cell)
                vals.append(clean_text(data_text))
                cur_col += 1

            if any(clean_text(v) for v in vals):
                table.append(vals)
                max_len = max(max_len, len(vals))

        if not table:
            return pd.DataFrame()
        table = [r + [""] * (max_len - len(r)) for r in table]
        return pd.DataFrame(table)

    # 找 worksheet，優先選 ss:Name='Holdings'。
    try:
        worksheets = [el for el in root.iter() if _local_name(el.tag) == "worksheet"]
    except Exception:
        worksheets = []
    if not worksheets:
        raise RuntimeError("Excel XML 中找不到 Worksheet。")

    scored = []
    for ws in worksheets:
        ws_name = clean_text(_attr_ss(ws, "Name"))
        df = _worksheet_to_df(ws)
        joined = " ".join(clean_text(x).lower() for x in df.astype(str).values.flatten().tolist()[:500]) if not df.empty else ""
        score = 0
        if ws_name.lower() == "holdings":
            score += 100
        if "fund holdings as of" in joined:
            score += 50
        if "ticker" in joined and "weight" in joined and ("market value" in joined or "quantity" in joined):
            score += 30
        if not df.empty:
            score += min(len(df), 20) / 100
        scored.append((score, ws_name, df))

    scored = sorted(scored, key=lambda x: x[0], reverse=True)
    best_score, best_name, best_df = scored[0]
    if best_df is None or best_df.empty or best_score <= 0:
        names = ", ".join(n or "<blank>" for _, n, _ in scored[:8])
        raise RuntimeError(f"Excel XML 找不到可用的 Holdings worksheet；worksheets={names}")

    # 讓後續 raw_columns / source trace 看得出來源。
    best_df.attrs["worksheet_name"] = best_name
    return best_df

def _read_excel_or_html_flexible(content):
    """讀取外部 holdings 下載檔：支援 xlsx / xls / Excel XML Spreadsheet / HTML table。"""
    errors = []

    # v3.6：如果開頭就是 XML，先判斷是否為 Excel XML Workbook。
    # 避免 openpyxl/xlrd 先吐出 File is not a zip file，掩蓋真正的 XML 錯誤頁原因。
    if _looks_like_xml_doc(content):
        try:
            raw = _read_xml_spreadsheet_flexible(content)
            if raw is not None and not raw.empty:
                return raw
        except Exception as e:
            errors.append(f"excel-xml: {e}")

    for engine in ["openpyxl", "xlrd", None]:
        try:
            kwargs = {"header": None}
            if engine:
                kwargs["engine"] = engine
            raw = pd.read_excel(io.BytesIO(content), **kwargs)
            if raw is not None and not raw.empty:
                return raw
        except Exception as e:
            errors.append(f"excel-{engine}: {e}")

    # 若不是 XML 開頭，仍再試一次 XML parser，避免前面有 BOM/雜訊。
    if not _looks_like_xml_doc(content):
        try:
            raw = _read_xml_spreadsheet_flexible(content)
            if raw is not None and not raw.empty:
                return raw
        except Exception as e:
            errors.append(f"excel-xml: {e}")

    txt = _decode_text_flexible(content)
    try:
        tables = pd.read_html(io.StringIO(txt))
        best = None
        best_score = -1
        for t in tables:
            # 統一成 header=None 的形狀，讓既有 header-row finder 接手。
            tmp = t.copy()
            tmp.loc[-1] = list(tmp.columns)
            tmp.index = tmp.index + 1
            tmp = tmp.sort_index().reset_index(drop=True)
            joined = " ".join(clean_text(x).lower() for x in tmp.astype(str).values.flatten().tolist()[:300])
            score = sum(k in joined for k in ["ticker", "holding", "name", "weight", "market value", "net assets"])
            if score > best_score:
                best = tmp
                best_score = score
        if best is not None and not best.empty:
            return best
    except Exception as e:
        errors.append(f"html: {e}")

    raise RuntimeError("無法解析 Excel/HTML holdings 下載檔；" + "；".join(errors[:6]))


def _json_find_first(obj, keys):
    """在 nested dict/list 裡找第一個指定 key。"""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj:
                return obj[k]
        for v in obj.values():
            found = _json_find_first(v, keys)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _json_find_first(v, keys)
            if found is not None:
                return found
    return None


def _json_column_names_from_obj(obj, row_len=None):
    """嘗試從 iShares DataTables JSON 的欄位定義取欄名。"""
    cols_obj = _json_find_first(obj, ["aoColumns", "columns", "cols", "headers", "headings"])
    names = []
    if isinstance(cols_obj, list):
        for c in cols_obj:
            if isinstance(c, dict):
                name = (
                    c.get("sTitle") or c.get("title") or c.get("name") or c.get("data") or
                    c.get("mData") or c.get("field") or c.get("label")
                )
                names.append(clean_text(name))
            else:
                names.append(clean_text(c))
    names = [n if n else f"col_{i}" for i, n in enumerate(names)]
    if row_len and len(names) < row_len:
        names += [f"col_{i}" for i in range(len(names), row_len)]
    if row_len and len(names) > row_len:
        names = names[:row_len]
    return names


def _records_from_ishares_json_obj(obj):
    """
    支援 iShares/BlackRock holdings JSON 常見格式：
    - DataTables: {aaData: [[...]], aoColumns: [{sTitle: ...}]}
    - {data: [{...}]} / {holdings: [{...}]}
    - nested list[dict]，自動挑出最像 holdings 的那組。
    """
    # 1) DataTables aaData：最常見。
    aa = _json_find_first(obj, ["aaData", "data", "holdings", "components", "items", "rows"])
    if isinstance(aa, list) and aa:
        if all(isinstance(r, dict) for r in aa):
            return pd.DataFrame(aa)
        if all(isinstance(r, (list, tuple)) for r in aa):
            max_len = max(len(r) for r in aa)
            names = _json_column_names_from_obj(obj, row_len=max_len)
            if not names or all(re.match(r"col_\d+", n or "") for n in names):
                # iShares 常見欄位順序保底：Ticker, Name, Sector, Asset Class, Market Value, Weight, Notional, Shares, Price, Location, Exchange, Currency, FX Rate, Market Currency, Accrual Date
                names = [
                    "ticker", "name", "sector", "asset_class", "market_value_usd", "weight_pct",
                    "notional_value", "shares_held", "price", "country", "exchange", "currency",
                    "fx_rate", "market_currency", "accrual_date",
                ][:max_len] + [f"col_{i}" for i in range(15, max_len)]
            return pd.DataFrame([list(r) + [None] * (max_len - len(r)) for r in aa], columns=names)

    # 2) 遞迴找最像 holdings 的 list[dict]。
    candidates = []
    def visit(x):
        if isinstance(x, list) and x and all(isinstance(i, dict) for i in x):
            joined_keys = " ".join(" ".join(map(str, d.keys())) for d in x[:5]).lower()
            score = sum(k in joined_keys for k in ["ticker", "symbol", "holding", "name", "weight", "market", "shares", "quantity"])
            candidates.append((score, len(x), x))
        elif isinstance(x, dict):
            for v in x.values():
                visit(v)
        elif isinstance(x, list):
            for v in x:
                visit(v)
    visit(obj)
    candidates = [c for c in candidates if c[0] >= 2]
    if candidates:
        candidates.sort(key=lambda t: (t[0], t[1]), reverse=True)
        return pd.DataFrame(candidates[0][2])

    raise RuntimeError("JSON 中找不到 holdings records。")


def _parse_external_holdings_json(content, ticker, source_url, source_name):
    if _looks_like_html_doc(content):
        raise RuntimeError("來源回傳 HTML/DOCTYPE，不是 holdings JSON。")
    txt = _decode_text_flexible(content)
    data = json.loads(txt)
    df = _records_from_ishares_json_obj(data)

    # JSON 欄位名稱可能是 DataTables 的 HTML/顯示名，先清一次。
    df.columns = _dedupe_columns([re.sub(r"<[^>]+>", " ", clean_text(c)) for c in df.columns])

    all_text = " ".join(clean_text(x) for x in df.astype(str).values.flatten().tolist()) + " " + txt[:3000]
    holding_asof = _extract_asof_from_text(all_text, prefer_latest=True)

    # 若 DataFrame 來自 aaData 且第一列不是 header，直接 standardize；
    # 若其實包含 header row，也讓 generic finder 試試，不成功就直接用現有欄位。
    try:
        header_idx = _find_generic_holdings_header_row(df)
        header = _dedupe_columns(df.iloc[header_idx].tolist())
        body = df.iloc[header_idx + 1:].copy()
        body.columns = header
        body = body.dropna(how="all").reset_index(drop=True)
    except Exception:
        body = df.dropna(how="all").reset_index(drop=True)

    # DataTables cell 可能含 <a>/<span>；轉成純文字再丟進既有欄位 mapping。
    def _strip_cell_html(x):
        s = clean_text(x)
        if "<" in s and ">" in s:
            try:
                return clean_text(BeautifulSoup(s, "html.parser").get_text(" "))
            except Exception:
                return re.sub(r"<[^>]+>", " ", s)
        return x
    body = body.applymap(_strip_cell_html)

    return _standardize_tema_holdings_df(body, ticker, holding_asof, source_url, source_name)


def _parse_external_holdings_csv(content, ticker, source_url, source_name):
    # 若舊 iShares ajax 回 HTML/DOCTYPE，不要硬當 CSV 解析，直接讓 fetcher 改試下一個 source。
    if _looks_like_html_doc(content):
        raise RuntimeError("來源回傳 HTML/DOCTYPE，不是 holdings CSV。")
    raw, txt = _read_csv_flexible(content)
    holding_asof = _extract_asof_from_text(txt, prefer_latest=True)
    header_idx = _find_generic_holdings_header_row(raw)
    header = _dedupe_columns(raw.iloc[header_idx].tolist())
    df = raw.iloc[header_idx + 1:].copy()
    df.columns = header
    df = df.dropna(how="all").reset_index(drop=True)
    return _standardize_tema_holdings_df(df, ticker, holding_asof, source_url, source_name)


def _parse_external_holdings_excel_or_html(content, ticker, source_url, source_name):
    raw = _read_excel_or_html_flexible(content)
    all_text = " ".join(clean_text(x) for x in raw.astype(str).values.flatten().tolist())
    holding_asof = _extract_asof_from_text(all_text, prefer_latest=True)
    header_idx = _find_generic_holdings_header_row(raw)
    header = _dedupe_columns(raw.iloc[header_idx].tolist())
    df = raw.iloc[header_idx + 1:].copy()
    df.columns = header
    df = df.dropna(how="all").reset_index(drop=True)
    return _standardize_tema_holdings_df(df, ticker, holding_asof, source_url, source_name)


def _walk_json(obj):
    """遞迴展開 JSON，用於 VanEck Get holdings 端點格式變動時的防呆。"""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk_json(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_json(v)


def _find_holding_records_in_json(obj):
    candidates = []

    def visit(x):
        if isinstance(x, list) and x and all(isinstance(i, dict) for i in x):
            keys = " ".join(" ".join(i.keys()) for i in x[:5]).lower()
            has_id = any(k in keys for k in ["ticker", "symbol", "identifier"])
            has_name = any(k in keys for k in ["name", "holding", "security", "description"])
            has_weight = any(k in keys for k in ["weight", "percent", "netasset", "net assets", "percentofnetassets"])
            has_value = any(k in keys for k in ["marketvalue", "market value", "value"])
            if has_id and (has_name or has_weight or has_value):
                candidates.append(x)
        if isinstance(x, dict):
            for v in x.values():
                visit(v)
        elif isinstance(x, list):
            for v in x:
                visit(v)

    visit(obj)
    if not candidates:
        return []
    return max(candidates, key=len)


def _parse_external_holdings_json_records(content, ticker, source_url, source_name):
    txt = _decode_text_flexible(content)
    data = json.loads(txt)
    records = _find_holding_records_in_json(data)
    if not records:
        raise RuntimeError("JSON 中找不到 holdings records。")
    df = pd.DataFrame(records)
    all_text = txt[:200000]
    holding_asof = _extract_asof_from_text(all_text, prefer_latest=True)
    return _standardize_tema_holdings_df(df, ticker, holding_asof, source_url, source_name)


def _parse_vaneck_holdings_from_page(ticker, page_url):
    """VanEck 下載失敗時的保底：從頁面 Daily Holdings 表抓 ticker/name/weight/market_value。"""
    r = http_get(page_url, timeout=30, retries=3)
    soup = BeautifulSoup(r.text, "html.parser")
    lines = [clean_text(x) for x in soup.get_text("\n").splitlines() if clean_text(x)]
    text = " ".join(lines)

    holding_asof = ""
    for line in lines:
        if "daily holdings" in line.lower() and "as of" in line.lower():
            holding_asof = _extract_asof_from_text(line, prefer_latest=True)
            break
    if not holding_asof:
        holding_asof = _extract_asof_from_text(text, prefer_latest=True)

    start = None
    for i, line in enumerate(lines):
        if line.lower() in ["ticker", "symbol"] and i + 3 < len(lines):
            window = " ".join(x.lower() for x in lines[i:i + 5])
            if "holding" in window and "net assets" in window:
                start = i + 4
                break
    if start is None:
        raise RuntimeError("VanEck 頁面 fallback 找不到 Daily Holdings 表頭。")

    rows = []
    i = start
    while i + 3 < len(lines):
        ticker_v = lines[i]
        name = lines[i + 1]
        weight = lines[i + 2]
        mv = lines[i + 3]
        stop_text = " ".join([ticker_v, name, weight, mv]).lower()
        if any(k in stop_text for k in ["scroll for more", "these are not recommendations", "portfolio", "fees", "distributions"]):
            break
        if re.search(r"[-+]?\d+(\.\d+)?", weight) and re.search(r"[-+]?\d", mv):
            rows.append({
                "ticker": ticker_v,
                "name": name,
                "weight_pct": weight,
                "market_value_usd": mv,
            })
            i += 4
        else:
            i += 1
        if len(rows) > 200:
            break

    if not rows:
        raise RuntimeError("VanEck 頁面 fallback 無法解析 Daily Holdings。")
    df = pd.DataFrame(rows)
    out = _standardize_tema_holdings_df(df, ticker, holding_asof, page_url, "vaneck_page_holdings_fallback")
    out["note"] = "VanEck Download XLS/JSON 無法讀取時使用頁面 Daily Holdings fallback；shares_held 可能為空。"
    return out


def fetch_vaneck_holdings(ticker, save_raw_dir=None):
    """VanEck SMH holdings：XLS -> JSON -> 頁面 fallback。"""
    ticker = clean_text(ticker).upper()
    errors = []

    for url in vaneck_holdings_xls_urls(ticker):
        try:
            r = http_get(url, timeout=45, retries=3)
            if SAVE_RAW_XLSX and save_raw_dir:
                ext = ".xls"
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}{ext}")
                with open(raw_path, "wb") as f:
                    f.write(r.content)
            out = _parse_external_holdings_excel_or_html(r.content, ticker, url, "vaneck_holdings_download_xls")
            if len(out) > 0:
                return out
            errors.append(f"{ticker} VanEck XLS 無有效持股列：{url}")
        except Exception as e:
            errors.append(f"{ticker} VanEck XLS 失敗：{url}；{e}")

    for url in VANECK_HOLDINGS_JSON_URLS.get(ticker, []):
        try:
            r = http_get(url, timeout=45, retries=3)
            out = _parse_external_holdings_json_records(r.content, ticker, url, "vaneck_holdings_json")
            if len(out) > 0:
                return out
            errors.append(f"{ticker} VanEck JSON 無有效持股列：{url}")
        except Exception as e:
            errors.append(f"{ticker} VanEck JSON 失敗：{url}；{e}")

    purl = vaneck_page_url(ticker)
    if purl:
        try:
            return _parse_vaneck_holdings_from_page(ticker, purl)
        except Exception as e:
            errors.append(f"{ticker} VanEck page fallback 失敗：{purl}；{e}")

    raise RuntimeError("；".join(errors) if errors else f"{ticker} 找不到 VanEck holdings 來源設定。")


def fetch_ishares_holdings(ticker, save_raw_dir=None):
    """iShares（含 EWT / EWJ / EWY）holdings：BlackRock Data Download API -> AJAX JSON -> 舊 CSV -> 舊 XLS。"""
    ticker = clean_text(ticker).upper()
    errors = []

    # 2026-07 最小改動：優先使用產品頁目前的官方 Data Download Excel API。
    for url in ishares_auto_fund_download_urls(ticker):
        try:
            content, final_url = fetch_ishares_fund_download_content(ticker, url)
            if SAVE_RAW_XLSX and save_raw_dir:
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}_fundDownload.xls")
                with open(raw_path, "wb") as f:
                    f.write(content)
            out = _parse_external_holdings_excel_or_html(content, ticker, final_url, "ishares_fund_download_excel")
            if len(out) > 0:
                return out
            errors.append(f"{ticker} iShares fundDownload 無有效持股列：{final_url}")
        except Exception as e:
            errors.append(f"{ticker} iShares fundDownload 失敗：{url}；{e}")

    # v3.6：官方 AJAX JSON fallback。通常比 CSV/XLS 下載檔更穩。
    json_headers = {
        "Accept": "application/json,text/javascript,*/*;q=0.01",
        "Referer": ishares_page_url(ticker) or "https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf",
        "X-Requested-With": "XMLHttpRequest",
    }
    try:
        _http_get_no_raise(json_headers["Referer"], timeout=30, retries=1, extra_headers={"Accept": "text/html,*/*"})
    except Exception:
        pass

    for url in list(dict.fromkeys(ISHARES_HOLDINGS_JSON_URLS.get(ticker, []) + ishares_auto_ajax_urls(ticker, "json"))):
        try:
            r = _http_get_no_raise(url, timeout=45, retries=3, extra_headers=json_headers)
            if SAVE_RAW_XLSX and save_raw_dir:
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}_ajax.json")
                with open(raw_path, "wb") as f:
                    f.write(r.content)
            out = _parse_external_holdings_json(r.content, ticker, getattr(r, "url", url), "ishares_holdings_ajax_json")
            if len(out) > 0:
                return out
            errors.append(f"{ticker} iShares AJAX JSON 無有效持股列：{url}")
        except Exception as e:
            errors.append(f"{ticker} iShares AJAX JSON 失敗：{url}；{e}")

    # 舊來源保留作 fallback：某些時間點仍可能可用。
    for url in list(dict.fromkeys(ISHARES_HOLDINGS_CSV_URLS.get(ticker, []) + ishares_auto_ajax_urls(ticker, "csv"))):
        try:
            r = http_get(url, timeout=45, retries=3)
            if SAVE_RAW_XLSX and save_raw_dir:
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}.csv")
                with open(raw_path, "wb") as f:
                    f.write(r.content)
            out = _parse_external_holdings_csv(r.content, ticker, url, "ishares_holdings_csv_legacy")
            if len(out) > 0:
                return out
            errors.append(f"{ticker} iShares legacy CSV 無有效持股列：{url}")
        except Exception as e:
            errors.append(f"{ticker} iShares legacy CSV 失敗：{url}；{e}")

    for url in list(dict.fromkeys(ISHARES_HOLDINGS_XLS_URLS.get(ticker, []) + ishares_auto_ajax_urls(ticker, "xls"))):
        try:
            r = http_get(url, timeout=45, retries=3)
            if SAVE_RAW_XLSX and save_raw_dir:
                raw_path = os.path.join(save_raw_dir, f"raw_holdings_{ticker}_{datetime.now(TZ).strftime('%Y%m%d_%H%M%S')}.xls")
                with open(raw_path, "wb") as f:
                    f.write(r.content)
            out = _parse_external_holdings_excel_or_html(r.content, ticker, url, "ishares_holdings_xls_legacy")
            if len(out) > 0:
                return out
            errors.append(f"{ticker} iShares legacy XLS 無有效持股列：{url}")
        except Exception as e:
            errors.append(f"{ticker} iShares legacy XLS 失敗：{url}；{e}")

    raise RuntimeError("；".join(errors) if errors else f"{ticker} 找不到 iShares holdings 來源設定。")


def _parse_money_like(x):
    """解析 $820.26、$47,249,600,000，以及 HTML 文字被切成 '$820 26' 的情況。"""
    s = clean_text(x)
    if not s:
        return pd.NA

    # 正常金額或小數
    m = re.search(r"\$?\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+\.[0-9]+|[0-9]+)", s)
    if m:
        # 若是 '$820 26' 這種 cents 被空白切開，補回小數點。
        tail = s[m.end():]
        # iShares 官網也可能以 $18,210 M / $1.25B 顯示 Net Assets of Fund。
        m_unit = re.match(r"\s*([KMB])\b", tail, flags=re.I)
        if m_unit:
            return scaled_number(m.group(1), m_unit.group(1))
        m_cent = re.match(r"\s+([0-9]{2})(?![0-9])", tail)
        if "$" in s[:m.start()+1] and "." not in m.group(1) and m_cent and len(m.group(1).replace(',', '')) <= 4:
            return safe_float(m.group(1) + "." + m_cent.group(1))
        return safe_float(m.group(1))
    return pd.NA


def _next_money_line(lines, start_idx, max_ahead=8):
    for j in range(start_idx + 1, min(len(lines), start_idx + 1 + max_ahead)):
        line = lines[j]
        # 優先找有 $ 或小數點的欄位，避免把日期 / 整數誤當 NAV。
        if "$" not in line and not re.search(r"\d+\.\d+", line):
            continue
        if j + 1 < len(lines) and re.fullmatch(r"[KMB]", lines[j + 1], flags=re.I):
            line = f"{line} {lines[j + 1]}"
        v = _parse_money_like(line)
        if not pd.isna(v):
            return v, j
    return pd.NA, None


def _next_numeric_line(lines, start_idx, max_ahead=6):
    for j in range(start_idx + 1, min(len(lines), start_idx + 1 + max_ahead)):
        v = safe_float(lines[j])
        if not pd.isna(v):
            return v, j
    return pd.NA, None


def _next_asof_line(lines, start_idx, max_ahead=6):
    for j in range(start_idx + 1, min(len(lines), start_idx + 1 + max_ahead)):
        d = _extract_asof_from_text(lines[j], prefer_latest=False)
        if d:
            return d, j
    return "", None


def fetch_vaneck_meta(ticker):
    ticker = clean_text(ticker).upper()
    page_url = vaneck_page_url(ticker)
    row = {
        "etf": ticker,
        "meta_asof": "",
        "fund_name": "",
        "nav": pd.NA,
        "shares_outstanding": pd.NA,
        "aum_usd": pd.NA,
        "net_cash_usd": pd.NA,
        "meta_source": "vaneck_page",
        "shares_outstanding_source": "not_available_on_vaneck_page",
        "source_url": page_url or "",
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "note": "",
        "provider": "vaneck",
    }
    if not page_url:
        row["meta_source"] = "missing_vaneck_page_url"
        row["note"] = "未在 VANECK_PAGE_URLS 設定 fund page URL。"
        return pd.DataFrame([row])

    try:
        r = http_get(page_url, timeout=30, retries=3)
        soup = BeautifulSoup(r.text, "html.parser")
        lines = [clean_text(x) for x in soup.get_text("\n").splitlines() if clean_text(x)]
        text = clean_text(" ".join(lines))

        h1 = soup.find("h1")
        if h1:
            row["fund_name"] = clean_text(h1.get_text(" "))
        if not row["fund_name"]:
            row["fund_name"] = f"VanEck {ticker} ETF"

        # VanEck 頁面常見形狀：NAV / $593.26 / as of July 08, 2026
        for i, line in enumerate(lines):
            low = line.lower()
            if low == "nav" and pd.isna(row["nav"]):
                row["nav"], idx = _next_numeric_line(lines, i, max_ahead=5)
                d, _ = _next_asof_line(lines, idx if idx is not None else i, max_ahead=5)
                if d:
                    row["meta_asof"] = d
            elif "total net assets" in low and pd.isna(row["aum_usd"]):
                # 下一行可能是 $71.28B
                for j in range(i + 1, min(len(lines), i + 5)):
                    m = re.search(r"\$?\s*([0-9,.]+)\s*([KMB])?", lines[j], flags=re.I)
                    if m:
                        row["aum_usd"] = scaled_number(m.group(1), m.group(2) or "")
                        break

        if not row["meta_asof"]:
            row["meta_asof"] = _extract_asof_from_text(text, prefer_latest=True)
        if pd.isna(row["nav"]):
            m_nav = re.search(r"\bNAV\b.*?\$+\s*([0-9,.]+)", text, flags=re.I)
            if m_nav:
                row["nav"] = safe_float(m_nav.group(1))
        if pd.isna(row["aum_usd"]):
            m_aum = re.search(r"Total Net Assets\s+\$?\s*([0-9,.]+)\s*([KMB]?)", text, flags=re.I)
            if m_aum:
                row["aum_usd"] = scaled_number(m_aum.group(1), m_aum.group(2))

        if pd.isna(row["shares_outstanding"]) and not pd.isna(row["aum_usd"]) and not pd.isna(row["nav"]) and float(row["nav"]) != 0:
            row["shares_outstanding"] = float(row["aum_usd"]) / float(row["nav"])
            row["shares_outstanding_source"] = "derived_aum_div_nav"
            row["note"] = "VanEck 頁面未直接解析到 Shares Outstanding，使用 Total Net Assets / NAV 反推。"
        elif pd.isna(row["shares_outstanding"]):
            row["note"] = "VanEck 頁面未直接提供 Shares Outstanding；ETF股數變化可能留空，但持股變化仍會列入報告。"

        return pd.DataFrame([row])
    except Exception as e:
        row["meta_source"] = "vaneck_page_error"
        row["shares_outstanding_source"] = "vaneck_page_error"
        row["note"] = str(e)
        return pd.DataFrame([row])


def fetch_ishares_meta(ticker):
    ticker = clean_text(ticker).upper()
    page_url = ishares_page_url(ticker)
    row = {
        "etf": ticker,
        "meta_asof": "",
        "fund_name": "",
        "nav": pd.NA,
        "shares_outstanding": pd.NA,
        "aum_usd": pd.NA,
        "net_cash_usd": pd.NA,
        "meta_source": "ishares_page",
        "shares_outstanding_source": "ishares_page",
        "source_url": page_url or "",
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "note": "",
        "provider": "ishares",
        "cusip": "",
        "num_holdings": pd.NA,
    }
    if not page_url:
        row["meta_source"] = "missing_ishares_page_url"
        row["shares_outstanding_source"] = "missing_ishares_page_url"
        row["note"] = "未在 ISHARES_PAGE_URLS 設定 fund page URL。"
        return pd.DataFrame([row])

    try:
        r = http_get(page_url, timeout=30, retries=3)
        soup = BeautifulSoup(r.text, "html.parser")
        lines = [clean_text(x) for x in soup.get_text("\n").splitlines() if clean_text(x)]
        text = clean_text(" ".join(lines))

        h1 = soup.find("h1")
        if h1:
            row["fund_name"] = clean_text(h1.get_text(" "))
        if not row["fund_name"]:
            row["fund_name"] = f"iShares {ticker} ETF"

        for i, line in enumerate(lines):
            low = line.lower()
            if low.startswith("nav as of") and pd.isna(row["nav"]):
                d = _extract_asof_from_text(line, prefer_latest=False)
                if d:
                    row["meta_asof"] = d
                row["nav"], _ = _next_money_line(lines, i, max_ahead=6)
            elif low == "net assets of fund" and pd.isna(row["aum_usd"]):
                row["aum_usd"], idx = _next_money_line(lines, i, max_ahead=6)
            elif low == "shares outstanding" and pd.isna(row["shares_outstanding"]):
                row["shares_outstanding"], idx = _next_numeric_line(lines, i, max_ahead=4)
                d, _ = _next_asof_line(lines, idx if idx is not None else i, max_ahead=4)
                if d and not row["meta_asof"]:
                    row["meta_asof"] = d
            elif low == "cusip":
                try:
                    row["cusip"] = lines[i + 1]
                except Exception:
                    pass
            elif low == "number of holdings":
                try:
                    row["num_holdings"] = safe_float(lines[i + 1])
                except Exception:
                    pass

        if not row["meta_asof"]:
            row["meta_asof"] = _extract_asof_from_text(text, prefer_latest=True)
        if pd.isna(row["nav"]):
            m_nav = re.search(r"NAV\s+as\s+of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2}).{0,80}?\$+\s*([0-9,.]+)", text, flags=re.I)
            if m_nav:
                row["meta_asof"] = yyyymmdd_to_iso(parse_any_date_to_yyyymmdd(m_nav.group(1)))
                row["nav"] = safe_float(m_nav.group(2))
        if pd.isna(row["aum_usd"]):
            m_aum = re.search(r"Net Assets of Fund\s+\$?\s*([0-9,.]+)(?:\s*([KMB])\b)?", text, flags=re.I)
            if m_aum:
                row["aum_usd"] = scaled_number(m_aum.group(1), m_aum.group(2) or "")
        if pd.isna(row["shares_outstanding"]):
            m_so = re.search(r"Shares Outstanding\s+([0-9,.]+)", text, flags=re.I)
            if m_so:
                row["shares_outstanding"] = safe_float(m_so.group(1))

        # v3.2 sanity：若 HTML 把小數點切掉導致 NAV 變成 62026 / 82026，改用 AUM / Shares 反推。
        if (
            not pd.isna(row.get("nav")) and float(row["nav"]) > 5000
            and not pd.isna(row.get("aum_usd"))
            and not pd.isna(row.get("shares_outstanding"))
            and float(row["shares_outstanding"]) != 0
        ):
            derived_nav = float(row["aum_usd"]) / float(row["shares_outstanding"])
            if 1 <= derived_nav <= 5000:
                row["note"] = (clean_text(row.get("note", "")) + "；" if clean_text(row.get("note", "")) else "") + "NAV 原始解析值異常，已用 Net Assets / Shares Outstanding 反推。"
                row["nav"] = derived_nav

        return pd.DataFrame([row])
    except Exception as e:
        row["meta_source"] = "ishares_page_error"
        row["shares_outstanding_source"] = "ishares_page_error"
        row["note"] = str(e)
        return pd.DataFrame([row])

# ============================================================
# 4D. Roundhill ETF holdings / meta（v3.8.47：週末更新歸檔至前一週五）
# 正確流程：
# 1) DailyNAV 的 Rate Date 用於 NAV / AUM；若官方日期是週六／週日，effective meta_asof 映射到前一個週五
# 2) holdings 依 Roundhill 官網規則，從美東今日往前回溯最多 15 日找檔案
# 3) CSV Date / As Of Date 若是週六／週日，仍採用該週末最新檔案內容，但 effective holding_asof 映射到前一個週五
# 4) 週末原始官方日期保留在 roundhill_official_*_asof 與 note；未來平日資料仍不會錯塞到較早快照
# 5) 依 holdings 的 Account 欄位嚴格篩選指定 ETF（DRAM / LYTE / CHAT / MAGS 等共用同一檔）
# ============================================================

ROUNDHILL_ASSET_BASE = "https://www.roundhillinvestments.com/assets/data"
# Roundhill 官網 JavaScript：從瀏覽器當日開始，遇 404 就往前找，最多嘗試 15 日。
ROUNDHILL_HOLDINGS_LOOKBACK_DAYS = 15
ROUNDHILL_HOLDINGS_FILENAME = "FilepointRoundhill.40RU.RU_Holdings_{mmddyyyy}.csv"
ROUNDHILL_DAILY_NAV_URL = f"{ROUNDHILL_ASSET_BASE}/FilepointRoundhill.40RU.RU_DailyNAV.csv"

# v3.8.47：Roundhill 週末才發布的更新視為前一個週五的快照內容。
# 例如官方資料日期 2026-08-09（日） -> effective as-of 2026-08-07（五）。
ROUNDHILL_WEEKEND_ASOF_TO_FRIDAY = True


def _roundhill_effective_asof_date(d):
    """Roundhill 週六／週日官方日期映射到前一個週五；平日維持原日期。"""
    if d is None or not ROUNDHILL_WEEKEND_ASOF_TO_FRIDAY:
        return d
    if d.weekday() == 5:      # Saturday -> Friday
        return d - timedelta(days=1)
    if d.weekday() == 6:      # Sunday -> Friday
        return d - timedelta(days=2)
    return d


def roundhill_page_url(ticker):
    return ROUNDHILL_PAGE_URLS.get(clean_text(ticker).upper())


def _roundhill_holdings_url_from_mmddyyyy(mmddyyyy):
    return f"{ROUNDHILL_ASSET_BASE}/" + ROUNDHILL_HOLDINGS_FILENAME.format(mmddyyyy=mmddyyyy)


def _roundhill_http_header_datetime_et(response):
    """
    解析 Roundhill HTTP Last-Modified，回傳：
      (raw_header, eastern_time_text, is_weekend)
    注意：Holdings 檔名日期不等於實際發布/更新日期；
    Last-Modified 若存在，較適合用來判斷是否在週末原地更新。
    """
    raw = clean_text(response.headers.get("Last-Modified", "")) if response is not None else ""
    if not raw:
        return "", "", pd.NA
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        et = dt.astimezone(ZoneInfo("America/New_York"))
        return raw, et.strftime("%Y/%m/%d %H:%M:%S %Z"), bool(et.weekday() in (5, 6))
    except Exception:
        return raw, "", pd.NA


def _parse_roundhill_date_value(value):
    """解析 Roundhill 日期，支援 MM/DD/YYYY、YYYY-MM-DD、YYYYMMDD 與 Excel serial。"""
    if value is None or pd.isna(value):
        return None
    s = clean_text(value)
    if not s:
        return None
    for fmt in ["%m/%d/%Y", "%m-%d-%Y", "%Y/%m/%d", "%Y-%m-%d", "%Y%m%d", "%m%d%Y"]:
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            pass
    d8 = parse_any_date_to_yyyymmdd(s)
    if d8:
        try:
            return datetime.strptime(d8, "%Y%m%d").date()
        except Exception:
            pass
    try:
        num = float(s)
        if 20000 <= num <= 80000:
            return (pd.Timestamp("1899-12-30") + pd.to_timedelta(num, unit="D")).date()
    except Exception:
        pass
    return None


def _find_roundhill_column(df, candidates):
    normalized = {}
    for c in df.columns:
        key = re.sub(r"[^a-z0-9]+", "", clean_text(c).lower())
        normalized[key] = c
    for name in candidates:
        key = re.sub(r"[^a-z0-9]+", "", clean_text(name).lower())
        if key in normalized:
            return normalized[key]
    return None


def _read_roundhill_csv_dataframe(content, required_any=None):
    """讀取 Roundhill CSV；可接受第一列即為表頭或前方有說明列。"""
    head = _short_content_head(content).lower()
    if head.startswith("<!doctype") or head.startswith("<html") or "<html" in head[:300]:
        raise RuntimeError("回傳 HTML，不是 Roundhill CSV")

    raw, _ = _read_csv_flexible(content)
    required_any = required_any or []
    header_idx = None
    for idx in range(min(len(raw), 40)):
        norms = {re.sub(r"[^a-z0-9]+", "", clean_text(x).lower()) for x in raw.iloc[idx].tolist()}
        if any(re.sub(r"[^a-z0-9]+", "", x.lower()) in norms for x in required_any):
            header_idx = idx
            break
    if header_idx is None:
        raise RuntimeError("找不到 Roundhill CSV 表頭列")

    header = _dedupe_columns(raw.iloc[header_idx].tolist())
    df = raw.iloc[header_idx + 1:].copy()
    df.columns = header
    return df.dropna(how="all").reset_index(drop=True)


def _fetch_roundhill_daily_nav_table():
    r = http_get(ROUNDHILL_DAILY_NAV_URL, timeout=45, retries=3)
    df = _read_roundhill_csv_dataframe(
        r.content,
        required_any=["Fund Ticker", "FundTicker", "NAV", "Rate Date"],
    )
    return df, r.content


def _find_roundhill_nav_row(df, ticker):
    ticker = clean_text(ticker).upper()
    ticker_col = _find_roundhill_column(df, ["Fund Ticker", "FundTicker", "Ticker", "Fund Symbol"])
    if not ticker_col:
        raise RuntimeError("Roundhill DailyNAV CSV 找不到 Fund Ticker 欄位")
    mask = df[ticker_col].fillna("").astype(str).str.strip().str.upper() == ticker
    hit = df[mask]
    if hit.empty:
        samples = sorted(df[ticker_col].dropna().astype(str).str.strip().str.upper().unique().tolist())[:50]
        raise RuntimeError(f"Roundhill DailyNAV CSV 找不到 {ticker}；可用代碼={samples}")
    return hit.iloc[0], ticker_col


def _roundhill_nav_value(navrow, df, candidates):
    c = _find_roundhill_column(df, candidates)
    return navrow[c] if c else pd.NA


def _roundhill_rate_date_for_ticker(ticker):
    """先抓 DailyNAV，再回傳該 ETF 的 Rate Date 與正式 holdings URL 日期。"""
    nav_df, nav_content = _fetch_roundhill_daily_nav_table()
    navrow, _ = _find_roundhill_nav_row(nav_df, ticker)
    dval = _roundhill_nav_value(navrow, nav_df, ["Rate Date", "RateDate", "NAV Date", "Date"])
    d = _parse_roundhill_date_value(dval)
    if not d:
        raise RuntimeError(f"Roundhill DailyNAV CSV 的 {ticker} 找不到有效 Rate Date：{dval}")
    return d, nav_df, navrow, nav_content


def _filter_roundhill_account_rows(df, ticker):
    """Roundhill holdings 共用檔以 Account 欄位區分 ETF。"""
    ticker = clean_text(ticker).upper()
    account_col = _find_roundhill_column(df, ["Account", "FundTicker", "Fund Ticker", "Fund"])
    if not account_col:
        raise RuntimeError("Roundhill holdings CSV 找不到 Account 欄位；欄位=" + " | ".join(map(str, df.columns)))
    vals = df[account_col].fillna("").astype(str).str.strip().str.upper()
    matched = df[vals == ticker].copy()
    if matched.empty:
        samples = sorted(vals[vals != ""].unique().tolist())[:60]
        raise RuntimeError(f"Roundhill holdings CSV 找不到 Account={ticker}；可用 Account={samples}")
    return matched, account_col


def _standardize_roundhill_holdings(df, ticker, holding_asof, source_url, account_col):
    ticker = clean_text(ticker).upper()
    raw_columns = [clean_text(c) for c in df.columns]
    colmap = {}
    mapping_groups = {
        "ticker": ["StockTicker", "Stock Ticker", "Ticker", "Symbol"],
        "name": ["SecurityName", "Security Name", "Name", "Company"],
        "cusip": ["CUSIP", "Identifier"],
        "weight_pct": ["Weightings", "Weighting", "Weight", "% of NAV"],
        "shares_held": ["Shares", "Shares Held", "Quantity"],
        "market_value_usd": ["MarketValue", "Market Value", "Mkt Value"],
    }
    for target, candidates in mapping_groups.items():
        c = _find_roundhill_column(df, candidates)
        if c:
            colmap[c] = target
    df = df.rename(columns=colmap)

    std_cols = [
        "ticker", "name", "shares_held", "weight_pct", "market_value_usd",
        "cusip", "isin", "sedol", "sector", "industry", "asset_class",
        "country", "currency",
    ]
    out = pd.DataFrame(index=df.index)
    for c in std_cols:
        out[c] = _coalesced_col(df, c) if c in df.columns else pd.NA

    out["ticker"] = out["ticker"].apply(lambda x: clean_text(x).upper())
    out["name"] = out["name"].apply(clean_text)
    for c in ["cusip", "isin", "sedol", "sector", "industry", "asset_class", "country", "currency"]:
        out[c] = out[c].apply(clean_text)
    out["shares_held"] = out["shares_held"].apply(safe_float)
    out["weight_pct"] = out["weight_pct"].apply(parse_pct)
    out["market_value_usd"] = out["market_value_usd"].apply(safe_float)

    identity = (
        out["ticker"].fillna("").astype(str) + " " +
        out["name"].fillna("").astype(str) + " " +
        out["cusip"].fillna("").astype(str)
    ).str.strip()
    out = out[identity != ""].copy()

    out.insert(0, "etf", ticker)
    out.insert(1, "holding_asof", holding_asof)
    out["holding_source"] = "roundhill_daily_nav_ratedate_holdings_csv"
    out["source_url"] = source_url
    out["fetched_at_taipei"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    out["raw_columns"] = " | ".join(raw_columns)
    out["roundhill_fund_column"] = account_col
    return out.reset_index(drop=True)


def _roundhill_next_weekday(d):
    """回傳 d 之後的下一個平日（Mon-Fri；不含美國假日判斷）。"""
    x = d + timedelta(days=1)
    while x.weekday() >= 5:
        x += timedelta(days=1)
    return x


def _resolve_roundhill_holding_date(fund_df, rate_date, request_date):
    """
    v3.8.53：修正 Roundhill holdings 日期語意。

    實際觀察：
      Holdings_08072026.csv 的 Last-Modified 在 2026/08/07 美東晚間，
      但 CSV Date=08/10/2026；因此 CSV Date 不可能代表 8/10 收盤後持倉。
      Holdings_08102026.csv 則出現 CSV Date=08/11/2026。

    因此：
    1) 官方檔名日期 request_date = 真正 holdings as-of。
    2) CSV Date / As Of Date 只作驗證；常見為檔名日或下一個平日。
    3) 不再用 CSV Date 覆寫 holding_asof。
    4) 週末檔名仍沿用既有映射到前一個週五的相容規則。
    """
    date_col = _find_roundhill_column(
        fund_df,
        [
            "Date", "As Of Date", "AsOfDate", "Holdings Date", "Holding Date",
            "Trade Date", "TradeDate", "Rate Date", "RateDate",
        ],
    )

    source_dates = []
    parsed_dates = []
    if date_col:
        for value in fund_df[date_col].dropna().tolist():
            s = clean_text(value)
            if s:
                source_dates.append(s)
            parsed = _parse_roundhill_date_value(value)
            if parsed is not None:
                parsed_dates.append(parsed)

    unique_dates = sorted(set(parsed_dates))
    holding_date = _roundhill_effective_asof_date(request_date)
    mapped = holding_date != request_date

    if unique_dates:
        expected_next = _roundhill_next_weekday(request_date)
        allowed = {request_date, expected_next}
        if request_date.weekday() in (5, 6):
            allowed.add(holding_date)
            allowed.add(_roundhill_next_weekday(holding_date))

        bad = [d for d in unique_dates if d not in allowed]
        if bad:
            detail = ",".join(d.strftime("%Y/%m/%d") for d in unique_dates)
            allowed_text = ",".join(sorted(d.strftime("%Y/%m/%d") for d in allowed))
            raise RuntimeError(
                f"Roundhill CSV Date={detail} 與檔名日期={request_date:%Y/%m/%d} "
                f"不符合目前已知規則；允許={allowed_text}。"
            )

        csv_role = (
            "csv_date_same_as_filename"
            if all(d == request_date for d in unique_dates)
            else "csv_date_next_weekday_effective_date"
        )
        date_source = f"filename_date_as_holding_asof;csv_column:{date_col};{csv_role}"
    else:
        date_source = "filename_date_as_holding_asof;csv_date_missing"

    if mapped:
        date_source += ";weekend_filename_mapped_to_previous_friday"

    official_holding_date = holding_date
    return holding_date, date_source, source_dates, unique_dates, official_holding_date


def fetch_roundhill_holdings(ticker, save_raw_dir=None):
    """
    v3.8.53 Roundhill holdings：
      - DailyNAV Rate Date 決定目標 holdings 日期。
      - 第一優先直接抓同日檔名：Rate Date=2026/08/10 -> Holdings_08102026.csv。
      - CSV Date 常是下一個平日，例如 Holdings_08102026.csv -> Date=08/11/2026；
        這是可接受的，不再因此拒絕 0810 檔。
      - holding_asof 以官方檔名日期為準。
      - 只有目標檔真的不可用時才向前回溯，且回溯檔保留自己的真實日期。
    """
    ticker = clean_text(ticker).upper()
    if not roundhill_page_url(ticker):
        raise RuntimeError(f"{ticker} 未設定 ROUNDHILL_PAGE_URLS。")

    rate_date, _, _, _ = _roundhill_rate_date_for_ticker(ticker)
    target_holding_date = _roundhill_effective_asof_date(rate_date)
    errors = []
    search_anchor_date = datetime.now(ZoneInfo("America/New_York")).date()

    candidate_dates = [target_holding_date]
    for offset in range(1, ROUNDHILL_HOLDINGS_LOOKBACK_DAYS):
        d = target_holding_date - timedelta(days=offset)
        if d not in candidate_dates:
            candidate_dates.append(d)
    candidate_dates = [d for d in candidate_dates if d <= search_anchor_date]

    for request_date in candidate_dates:
        mmddyyyy = request_date.strftime("%m%d%Y")
        url = _roundhill_holdings_url_from_mmddyyyy(mmddyyyy)

        try:
            r = http_get(url, timeout=45, retries=1)
            roundhill_last_modified_raw, roundhill_last_modified_et, roundhill_last_modified_weekend = _roundhill_http_header_datetime_et(r)
            roundhill_etag = clean_text(r.headers.get("ETag", ""))

            all_df = _read_roundhill_csv_dataframe(
                r.content,
                required_any=["Account", "SecurityName", "StockTicker", "Weightings"],
            )
            fund_df, account_col = _filter_roundhill_account_rows(all_df, ticker)

            holding_date, holding_date_source, source_dates, parsed_dates, official_holding_date = _resolve_roundhill_holding_date(
                fund_df=fund_df,
                rate_date=rate_date,
                request_date=request_date,
            )

            holding_asof = holding_date.strftime("%Y/%m/%d")
            official_holding_asof = official_holding_date.strftime("%Y/%m/%d")
            out = _standardize_roundhill_holdings(fund_df, ticker, holding_asof, url, account_col)

            source_filename_date = request_date.strftime("%Y/%m/%d")
            out["roundhill_source_filename_date"] = source_filename_date
            out["roundhill_holdings_filename_date"] = source_filename_date
            out["roundhill_holdings_file_date"] = source_filename_date
            out["roundhill_http_last_modified_raw"] = roundhill_last_modified_raw
            out["roundhill_http_last_modified_et"] = roundhill_last_modified_et
            out["roundhill_http_last_modified_weekend"] = roundhill_last_modified_weekend
            out["roundhill_http_etag"] = roundhill_etag
            out["roundhill_official_holding_asof"] = official_holding_asof
            out["roundhill_weekend_mapped_to_friday"] = bool(request_date != holding_date)

            csv_date_text = ",".join(d.strftime("%Y/%m/%d") for d in parsed_dates)
            out["roundhill_csv_effective_date"] = csv_date_text
            out["roundhill_holding_asof_basis"] = "official_filename_date"
            exact_target_match = (holding_date == target_holding_date)
            out["roundhill_exact_target_date_match"] = exact_target_match
            out["roundhill_newer_candidate_failures"] = " | ".join(errors[-8:]) if errors else ""

            if out.empty:
                raise RuntimeError(f"Roundhill holdings CSV 已取得，但 Account={ticker} 篩選後沒有資料。")

            weight_sum = float(pd.to_numeric(out["weight_pct"], errors="coerce").sum())
            if len(out) > 250 or not (70 <= weight_sum <= 130):
                raise RuntimeError(
                    f"{ticker} Roundhill 篩選結果異常：rows={len(out)}、weight_sum={weight_sum:.4f}%；"
                    "請確認 Account 與 Weightings 欄位。"
                )

            if SAVE_RAW_XLSX and save_raw_dir:
                actual_key = holding_date.strftime("%Y%m%d")
                raw_path = os.path.join(
                    save_raw_dir,
                    f"raw_holdings_{ticker}_{actual_key}_source_{mmddyyyy}_{datetime.now(TZ).strftime('%H%M%S')}.csv",
                )
                with open(raw_path, "wb") as f:
                    f.write(r.content)

            out["note"] = (
                f"Roundhill DailyNAV Rate Date={rate_date.strftime('%Y/%m/%d')}；"
                f"target_holding_date={target_holding_date.strftime('%Y/%m/%d')}；"
                f"命中 holdings 檔案={mmddyyyy}；"
                f"holding_asof={holding_asof}（官方檔名日期）；"
                f"CSV Date={csv_date_text or 'N/A'}（下一交易/生效日稽核，不作 holding_asof）；"
                f"HTTP Last-Modified={roundhill_last_modified_raw or 'N/A'}；"
                f"Last-Modified(ET)={roundhill_last_modified_et or 'N/A'}；"
                f"holding_date_source={holding_date_source}；"
                f"exact_target_match={exact_target_match}；"
                f"Account={ticker}；rows={len(out)}；weight_sum={weight_sum:.4f}%；"
                f"較近候選未採用={out['roundhill_newer_candidate_failures'].iloc[0] or 'none'}."
            )
            return out

        except Exception as e:
            errors.append(f"{mmddyyyy}: {e}")

    raise RuntimeError(
        f"{ticker} Roundhill holdings 找不到 target={target_holding_date:%Y/%m/%d} "
        f"或最近 {ROUNDHILL_HOLDINGS_LOOKBACK_DAYS} 日可用 CSV；"
        + " | ".join(errors[-8:])
    )

def fetch_roundhill_meta(ticker):
    """Roundhill meta 取官方 DailyNAV；週末 Rate Date 的 effective meta_asof 映射到前一個週五。"""
    ticker = clean_text(ticker).upper()
    row = {
        "etf": ticker, "meta_asof": "", "fund_name": "", "nav": pd.NA,
        "shares_outstanding": pd.NA, "aum_usd": pd.NA, "net_cash_usd": pd.NA,
        "meta_source": "roundhill_daily_nav_csv", "shares_outstanding_source": "roundhill_daily_nav_csv",
        "source_url": ROUNDHILL_DAILY_NAV_URL,
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "note": "", "provider": "roundhill", "cusip": "", "isin": "",
        "inception_date": "", "expense_ratio": "", "primary_exchange": "", "num_holdings": pd.NA,
        "roundhill_official_meta_asof": "", "roundhill_weekend_mapped_to_friday": False,
    }
    try:
        rate_date, df, navrow, _ = _roundhill_rate_date_for_ticker(ticker)
        effective_rate_date = _roundhill_effective_asof_date(rate_date)
        row["roundhill_official_meta_asof"] = rate_date.strftime("%Y/%m/%d")
        row["roundhill_weekend_mapped_to_friday"] = bool(rate_date != effective_rate_date)
        row["meta_asof"] = effective_rate_date.strftime("%Y/%m/%d")
        row["fund_name"] = clean_text(_roundhill_nav_value(navrow, df, ["Fund Name", "FundName", "Name"])) or f"Roundhill {ticker} ETF"
        row["cusip"] = clean_text(_roundhill_nav_value(navrow, df, ["CUSIP"]))
        row["nav"] = safe_float(_roundhill_nav_value(navrow, df, ["NAV", "Net Asset Value"]))
        row["aum_usd"] = safe_float(_roundhill_nav_value(navrow, df, ["Net Assets", "AUM", "Assets Under Management"]))
        row["shares_outstanding"] = safe_float(_roundhill_nav_value(navrow, df, ["Shares Outstanding", "Outstanding Shares"]))

        mapping_note = (
            f"Roundhill DailyNAV official Rate Date={row['roundhill_official_meta_asof']}；"
            f"effective meta_asof={row['meta_asof']}"
            + ("（週末映射到前一個週五）" if row["roundhill_weekend_mapped_to_friday"] else "")
            + "。"
        )
        if pd.isna(row["shares_outstanding"]) and not pd.isna(row["aum_usd"]) and not pd.isna(row["nav"]) and float(row["nav"]) != 0:
            row["shares_outstanding"] = float(row["aum_usd"]) / float(row["nav"])
            row["shares_outstanding_source"] = "derived_aum_div_nav"
            row["note"] = mapping_note + " DailyNAV CSV 未提供 Shares Outstanding，使用 Net Assets / NAV 反推。"
        else:
            row["note"] = mapping_note
        return pd.DataFrame([row])
    except Exception as e:
        row["meta_source"] = "roundhill_daily_nav_csv_error"
        row["shares_outstanding_source"] = "roundhill_daily_nav_csv_error"
        row["note"] = str(e)
        return pd.DataFrame([row])


# ============================================================
# 4E. v3.8.42：Roundhill MAGX + REX / T-REX 官方全槓桿 ETF 最新資料
# ============================================================


_REX_REQUEST_LOCK = threading.Lock()
_REX_LAST_REQUEST_MONOTONIC = 0.0


def _rex_wait_for_request_slot(min_interval=None):
    """所有執行緒共用 REX 請求節流，避免清單尾端商品收到 HTTP 429。"""
    global _REX_LAST_REQUEST_MONOTONIC
    interval = REX_REQUEST_MIN_INTERVAL if min_interval is None else max(0.0, float(min_interval))
    with _REX_REQUEST_LOCK:
        now = time.monotonic()
        wait_seconds = interval - (now - _REX_LAST_REQUEST_MONOTONIC)
        if wait_seconds > 0:
            time.sleep(wait_seconds)
        _REX_LAST_REQUEST_MONOTONIC = time.monotonic()


def _rex_retry_after_seconds(response, attempt):
    retry_after = clean_text(getattr(response, "headers", {}).get("Retry-After", ""))
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except Exception:
            pass
    return min(
        REX_RATE_LIMIT_BACKOFF_MAX,
        REX_RATE_LIMIT_BACKOFF_BASE * (2 ** max(0, attempt)),
    )


def _rex_http_get(url, timeout=None, retries=None):
    """
    REX 官方專用 HTTP：
    1) 全域限制請求起始頻率；
    2) 429 優先遵循 Retry-After，否則指數退避；
    3) requests 仍失敗時，使用 curl_cffi 模擬 Chrome，只連線 REX 官方網址。
    """
    timeout = int(timeout or REX_PRODUCT_PAGE_TIMEOUT)
    retries = max(int(retries or REX_PRODUCT_PAGE_RETRIES), REX_RATE_LIMIT_MAX_RETRIES)
    headers = {
        "User-Agent": SESSION.headers.get("User-Agent", "Mozilla/5.0"),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": REX_LEVERAGED_PRODUCT_LIST_URL,
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    last_err = None

    for attempt in range(retries):
        try:
            _rex_wait_for_request_slot()
            r = SESSION.get(url, headers=headers, timeout=timeout)
            if r.status_code == 429:
                wait_seconds = _rex_retry_after_seconds(r, attempt) + random.uniform(0.20, 0.80)
                if REX_SHOW_RATE_LIMIT_WAIT:
                    print(
                        f"REX HTTP 429：{url}；等待 {wait_seconds:.1f} 秒後重試 "
                        f"({attempt + 1}/{retries})"
                    )
                time.sleep(wait_seconds)
                last_err = RuntimeError(f"429 Too Many Requests: {url}")
                continue
            r.raise_for_status()
            if not r.encoding or r.encoding.lower() in {"iso-8859-1", "ascii"}:
                r.encoding = r.apparent_encoding
            return r
        except Exception as e:
            last_err = e
            if attempt + 1 < retries:
                wait_seconds = min(
                    REX_RATE_LIMIT_BACKOFF_MAX,
                    0.8 + REX_RATE_LIMIT_BACKOFF_BASE * (2 ** attempt),
                ) + random.uniform(0.10, 0.50)
                time.sleep(wait_seconds)

    if REX_USE_CURL_CFFI_FALLBACK:
        try:
            from curl_cffi import requests as curl_requests
            for attempt in range(3):
                _rex_wait_for_request_slot(max(REX_REQUEST_MIN_INTERVAL, 1.25))
                r = curl_requests.get(
                    url,
                    headers=headers,
                    timeout=timeout,
                    impersonate=REX_CURL_IMPERSONATE,
                    allow_redirects=True,
                )
                if r.status_code == 429:
                    wait_seconds = _rex_retry_after_seconds(r, attempt + 2) + random.uniform(0.30, 0.90)
                    if REX_SHOW_RATE_LIMIT_WAIT:
                        print(
                            f"REX curl_cffi HTTP 429：{url}；等待 {wait_seconds:.1f} 秒後重試 "
                            f"({attempt + 1}/3)"
                        )
                    time.sleep(wait_seconds)
                    last_err = RuntimeError(f"curl_cffi 429 Too Many Requests: {url}")
                    continue
                r.raise_for_status()
                return r
        except Exception as e:
            last_err = e

    raise RuntimeError(f"REX 官方 HTTP 讀取失敗：{url}，err={last_err}")


def _rex_fallback_product_rows():
    rows = []
    for ticker, reference_security, target, exposure in REX_FALLBACK_PRODUCTS:
        rows.append({
            "etf": ticker,
            "reference_security": reference_security,
            "target": target,
            "exposure": exposure,
            "reset_period": "Daily",
            "product_url": REX_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower()),
            "product_list_source": "rexshares_t_rex_fallback_20260731",
        })
    return rows


def _parse_rex_leveraged_product_list_html(html, base_url=REX_LEVERAGED_PRODUCT_LIST_URL):
    """從 REX 官方頁的 T-REX 導覽連結動態解析所有目前列出的 ±2X ETF。"""
    soup = BeautifulSoup(html, "html.parser")
    products = {}

    for a in soup.find_all("a", href=True):
        label = clean_text(a.get_text(" ", strip=True))
        m = re.fullmatch(
            r"([A-Z0-9]{2,6})\s*\|\s*([+-])\s*2X\s+Daily\s+(.+?)",
            label,
            flags=re.I,
        )
        if not m:
            continue

        ticker = m.group(1).upper()
        sign = m.group(2)
        reference_security = clean_text(m.group(3))
        href = urljoin(base_url, clean_text(a.get("href")))

        # 只接受 REX 官方商品頁，排除外站與文件連結。
        if "rexshares.com/" not in href.lower():
            continue
        if any(x in href.lower() for x in ["/wp-content/", ".pdf", "t-rex-leveraged-etfs"]):
            continue

        products[ticker] = {
            "etf": ticker,
            "reference_security": reference_security,
            "target": "2X" if sign == "+" else "-2X",
            "exposure": "Long" if sign == "+" else "Short",
            "reset_period": "Daily",
            "product_url": href,
            "product_list_source": "rexshares_t_rex_official_dynamic",
        }

    return list(products.values())


def fetch_rex_leveraged_product_list():
    """優先動態讀取 REX 官方清單；解析失敗時才使用內建官方備援名單。"""
    errors = []
    try:
        r = _rex_http_get(
            REX_LEVERAGED_PRODUCT_LIST_URL,
            timeout=REX_PRODUCT_PAGE_TIMEOUT,
            retries=REX_PRODUCT_PAGE_RETRIES,
        )
        rows = _parse_rex_leveraged_product_list_html(r.text, REX_LEVERAGED_PRODUCT_LIST_URL)
        if len(rows) >= REX_DYNAMIC_LIST_MIN_COUNT:
            rows = sorted(rows, key=lambda x: x["etf"])
            return rows, errors
        errors.append(
            f"REX 官方清單頁僅解析到 {len(rows)} 檔，低於門檻 {REX_DYNAMIC_LIST_MIN_COUNT}；改用備援名單。"
        )
    except Exception as e:
        errors.append(f"REX 官方槓桿 ETF 清單頁讀取失敗：{e}；改用備援名單。")

    return sorted(_rex_fallback_product_rows(), key=lambda x: x["etf"]), errors


def _rex_stat_token_to_float(value):
    value = clean_text(value)
    if not value or value.upper() in {"--", "N/A", "NA", "TBD", "-"}:
        return pd.NA
    return safe_float(value)


def _parse_rex_official_product_page(url, ticker="", list_info=None):
    """解析任一 REX / T-REX 官方商品頁的基金名稱、日期、NAV、市價、折溢價、AUM 與股數。"""
    ticker = clean_text(ticker).upper()
    list_info = dict(list_info or {})
    r = _rex_http_get(url, timeout=REX_PRODUCT_PAGE_TIMEOUT, retries=REX_PRODUCT_PAGE_RETRIES)
    soup = BeautifulSoup(r.text, "html.parser")
    text = clean_text(soup.get_text(" ", strip=True))

    token = r"(?:--|N/?A|TBD|[-+]?\$?\s*\d[\d,]*(?:\.\d+)?)"
    summary_pattern = re.compile(
        rf"As\s+of\s+(?P<asof>\d{{1,2}}/\d{{1,2}}/\d{{4}})\s+"
        rf"NAV\s+(?P<nav>{token})\s+"
        rf"NAV\s+Change\s*\(\$\).*?"
        rf"Closing\s+Price\s+(?P<closing>{token})\s+"
        rf"Median\s+Bid/Ask\s+Spread\s+(?P<spread>{token})%?\s+"
        rf"Discount/Premium\s+(?P<premium>{token})%?\s+"
        rf"Fund\s+Assets\s+(?P<aum>{token})\s+"
        rf"Shares\s+Outstanding\s+(?P<shares>{token})",
        flags=re.I | re.S,
    )
    m = summary_pattern.search(text)

    if m:
        result = {
            "asof_raw": clean_text(m.group("asof")),
            "nav": _rex_stat_token_to_float(m.group("nav")),
            "closing_price": _rex_stat_token_to_float(m.group("closing")),
            "median_bid_ask_spread_30d_pct": _rex_stat_token_to_float(m.group("spread")),
            "premium_discount_pct": _rex_stat_token_to_float(m.group("premium")),
            "aum_usd": _rex_stat_token_to_float(m.group("aum")),
            "shares_outstanding": _rex_stat_token_to_float(m.group("shares")),
        }
    else:
        # 頁面結構小幅改動時仍以固定欄名逐欄解析；只接受第一個基金摘要區的 As of。
        asof_m = re.search(r"As\s+of\s+(\d{1,2}/\d{1,2}/\d{4})", text, flags=re.I)

        def field(label, suffix=""):
            mm = re.search(
                rf"{label}\s+({token}){suffix}",
                text,
                flags=re.I,
            )
            return _rex_stat_token_to_float(mm.group(1)) if mm else pd.NA

        result = {
            "asof_raw": asof_m.group(1) if asof_m else "",
            "nav": field(r"NAV"),
            "closing_price": field(r"Closing\s+Price"),
            "median_bid_ask_spread_30d_pct": field(r"Median\s+Bid/Ask\s+Spread", r"%?"),
            "premium_discount_pct": field(r"Discount/Premium", r"%?"),
            "aum_usd": field(r"Fund\s+Assets"),
            "shares_outstanding": field(r"Shares\s+Outstanding"),
        }

    asof_key = parse_any_date_to_yyyymmdd(result.get("asof_raw"))
    if not asof_key:
        raise RuntimeError(f"REX 官方頁找不到有效 As of 日期：{ticker or url}")
    result["meta_asof_key"] = asof_key

    # 基金名稱：優先使用 Fund Objective 中的正式名稱。
    fund_name = ""
    name_patterns = [
        r"Fund\s+Objective:\s+The\s+(.+?ETF)\s+\(the\s+[“\"']?Fund",
        r"The\s+(.+?Daily\s+Target\s+ETF)\s+\(the\s+[“\"']?Fund",
    ]
    for pat in name_patterns:
        nm = re.search(pat, text, flags=re.I | re.S)
        if nm:
            fund_name = clean_text(nm.group(1))
            break
    if not fund_name:
        target_word = "2X Long" if list_info.get("exposure") == "Long" else "2X Inverse"
        fund_name = f"T-REX {target_word} {list_info.get('reference_security', ticker)} Daily Target ETF"
    result["fund_name"] = fund_name

    inception_m = re.search(r"Fund\s+Inception\s+(\d{1,2}/\d{1,2}/\d{4})", text, flags=re.I)
    result["inception_date"] = inception_m.group(1) if inception_m else ""
    result["options_available"] = "Yes" if re.search(r"Options\s+Available", text, flags=re.I) else ""

    underlying_m = re.search(r"Underlying\s+Ticker\s+([A-Za-z0-9.\-]+)", text, flags=re.I)
    result["reference_security"] = (
        clean_text(underlying_m.group(1)).upper()
        if underlying_m
        else clean_text(list_info.get("reference_security", ""))
    )
    return result


def _build_rex_leveraged_row(product, snapshot_date):
    snapshot_date = normalize_date_input(snapshot_date)
    expected_iso = yyyymmdd_to_iso(snapshot_date)
    ticker = clean_text(product.get("etf")).upper()
    product_url = clean_text(product.get("product_url")) or REX_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower())

    row = {
        "etf": ticker,
        "issuer": "REX/T-REX",
        "snapshot_date": snapshot_date,
        "meta_asof": "",
        "fund_name": "",
        "reference_security": clean_text(product.get("reference_security")),
        "target": clean_text(product.get("target")),
        "exposure": clean_text(product.get("exposure")),
        "reset_period": clean_text(product.get("reset_period")) or "Daily",
        "inception_date": "",
        "options_available": "",
        "nav": pd.NA,
        "closing_price": pd.NA,
        "premium_discount_usd": pd.NA,
        "premium_discount_pct": pd.NA,
        "median_bid_ask_spread_30d_pct": pd.NA,
        "aum_usd": pd.NA,
        "shares_outstanding": pd.NA,
        "holdings_csv_shares_outstanding": pd.NA,
        "nav_source": "rexshares_official_product_page",
        "market_price_source": "rexshares_official_product_page",
        "aum_source": "rexshares_official_product_page",
        "premium_discount_source": "rexshares_official_product_page",
        "shares_outstanding_source": "rexshares_official_product_page",
        "shares_date_check": "",
        "holdings_csv_asof": "",
        "holdings_csv_asof_source": "",
        "holdings_csv_trade_date_raw": "",
        "expected_meta_asof": expected_iso,
        "product_page_asof_raw": "",
        "official_page_date_check": "",
        "holdings_csv_url": "",
        "product_list_source": clean_text(product.get("product_list_source")),
        "product_url": product_url,
        "meta_source": "rexshares_official_product_page",
        "source_url": product_url,
        "note": "",
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
    }

    try:
        data = _parse_rex_official_product_page(product_url, ticker=ticker, list_info=product)
        rate_key = data["meta_asof_key"]
        row["meta_asof"] = yyyymmdd_to_iso(rate_key)
        row["product_page_asof_raw"] = data.get("asof_raw", "")
        row["fund_name"] = data.get("fund_name", "")
        row["reference_security"] = data.get("reference_security") or row["reference_security"]
        row["inception_date"] = data.get("inception_date", "")
        row["options_available"] = data.get("options_available", "")
        row["nav"] = data.get("nav", pd.NA)
        row["closing_price"] = data.get("closing_price", pd.NA)
        row["premium_discount_pct"] = data.get("premium_discount_pct", pd.NA)
        row["median_bid_ask_spread_30d_pct"] = data.get("median_bid_ask_spread_30d_pct", pd.NA)
        row["aum_usd"] = data.get("aum_usd", pd.NA)
        row["shares_outstanding"] = data.get("shares_outstanding", pd.NA)

        row["official_page_date_check"] = (
            f"matched:{row['meta_asof']}"
            if rate_key == snapshot_date
            else f"mismatch:expected={expected_iso},official={row['meta_asof']}"
        )
        row["shares_date_check"] = row["official_page_date_check"]

        if not pd.isna(row["closing_price"]) and not pd.isna(row["nav"]):
            row["premium_discount_usd"] = float(row["closing_price"]) - float(row["nav"])

        if (
            pd.isna(row["premium_discount_pct"])
            and not pd.isna(row["closing_price"])
            and not pd.isna(row["nav"])
            and float(row["nav"]) != 0
        ):
            row["premium_discount_pct"] = (
                (float(row["closing_price"]) - float(row["nav"])) / float(row["nav"]) * 100
            )
            row["premium_discount_source"] = "derived_rex_official_market_price_minus_nav"

        notes = [f"REX Shares 官方產品頁 As of={row['meta_asof']}。"]
        errors = []
        if rate_key != snapshot_date:
            msg = f"官方日期與合併快照日期不同：expected={expected_iso}, actual={row['meta_asof']}。"
            notes.append(msg)
            errors.append(f"REX {ticker} {msg}")

        missing = [
            c for c in ["nav", "closing_price", "aum_usd", "shares_outstanding"]
            if pd.isna(row[c])
        ]
        if missing:
            msg = "官方頁缺少欄位：" + ", ".join(missing) + "。"
            notes.append(msg)
            errors.append(f"REX {ticker} {msg}")
        row["note"] = " ".join(notes)
        return row, errors

    except Exception as e:
        error_source = "rexshares_official_product_page_error"
        for c in [
            "nav_source", "market_price_source", "aum_source",
            "premium_discount_source", "shares_outstanding_source", "meta_source",
        ]:
            row[c] = error_source
        row["official_page_date_check"] = "error"
        row["shares_date_check"] = "error"
        row["note"] = str(e)
        return row, [f"REX {ticker} 槓桿 ETF 資料抓取失敗：{e}"]


def _rex_row_needs_retry(row):
    if clean_text(row.get("official_page_date_check", "")) == "error":
        return True
    return any(
        pd.isna(row.get(c, pd.NA))
        for c in ["nav", "closing_price", "aum_usd", "shares_outstanding"]
    )


def fetch_rex_leveraged_snapshot(snapshot_date):
    """
    抓取 REX 官方目前全部 T-REX 槓桿／反向 ETF。
    首輪低並行抓取；之後只對 HTTP 錯誤或核心欄位缺失的 ETF 逐檔重試。
    """
    snapshot_date = normalize_date_input(snapshot_date)
    products, list_errors = fetch_rex_leveraged_product_list()
    product_by_ticker = {
        clean_text(product.get("etf")).upper(): product
        for product in products
    }
    row_by_ticker = {}
    error_by_ticker = {}

    with ThreadPoolExecutor(max_workers=min(REX_MAX_WORKERS, max(1, len(products)))) as executor:
        future_map = {
            executor.submit(_build_rex_leveraged_row, product, snapshot_date): product
            for product in products
        }
        completed = 0
        success = 0
        total = len(future_map)
        for future in as_completed(future_map):
            product = future_map[future]
            ticker = clean_text(product.get("etf")).upper()
            completed += 1
            try:
                row, row_errors = future.result()
            except Exception as e:
                row = {
                    "etf": ticker,
                    "issuer": "REX/T-REX",
                    "snapshot_date": snapshot_date,
                    "official_page_date_check": "error",
                    "meta_source": "rexshares_official_product_page_error",
                    "note": str(e),
                }
                row_errors = [f"REX {ticker} 執行緒處理失敗：{e}"]

            row_by_ticker[ticker] = row
            error_by_ticker[ticker] = row_errors
            if clean_text(row.get("official_page_date_check", "")).startswith("matched:"):
                success += 1

            if REX_SHOW_PROGRESS and (completed == 1 or completed % 5 == 0 or completed == total):
                print(f"REX 官方產品頁：{completed}/{total}，日期匹配 {success}/{total}")

    # v3.8.42：只補抓失敗 ETF，避免已成功的 40 檔再次對官網造成負擔。
    for pass_no in range(1, REX_FAILED_PRODUCT_RETRY_PASSES + 1):
        failed_tickers = [
            ticker for ticker, row in row_by_ticker.items()
            if _rex_row_needs_retry(row)
        ]
        if not failed_tickers:
            break

        wait_seconds = REX_FAILED_PRODUCT_RETRY_DELAY * pass_no
        if REX_SHOW_PROGRESS:
            print(
                f"REX 官方產品頁第 {pass_no + 1} 輪：待補 {len(failed_tickers)} 檔；"
                f"先等待 {wait_seconds:.1f} 秒"
            )
        time.sleep(wait_seconds)

        remaining = 0
        for index, ticker in enumerate(failed_tickers, start=1):
            product = product_by_ticker[ticker]
            row, row_errors = _build_rex_leveraged_row(product, snapshot_date)
            row_by_ticker[ticker] = row
            error_by_ticker[ticker] = row_errors
            if _rex_row_needs_retry(row):
                remaining += 1
            if REX_SHOW_PROGRESS:
                print(
                    f"REX 第 {pass_no + 1} 輪：{index}/{len(failed_tickers)}，"
                    f"目前仍缺 {remaining} 檔"
                )

    rows = [row_by_ticker[ticker] for ticker in sorted(row_by_ticker)]
    errors = list(list_errors)
    for ticker in sorted(error_by_ticker):
        errors.extend(error_by_ticker[ticker])

    df = pd.DataFrame(rows)
    if not df.empty:
        df["etf"] = df["etf"].apply(lambda x: clean_text(x).upper())
        df = df.sort_values("etf").reset_index(drop=True)

    if REX_SHOW_PROGRESS:
        failed = [
            clean_text(row.get("etf")).upper()
            for row in rows
            if _rex_row_needs_retry(row)
        ]
        matched = sum(
            clean_text(row.get("official_page_date_check", "")).startswith("matched:")
            for row in rows
        )
        if failed:
            print(
                f"REX 官方產品頁最終：日期匹配 {matched}/{len(rows)}；"
                f"仍缺欄位：{', '.join(failed)}"
            )
        else:
            print(f"REX 官方產品頁最終：日期匹配 {matched}/{len(rows)}；全部完成")

    return df, errors



# ============================================================
# 4F. v3.8.45：GraniteShares 官方 Holdings XLS 日期對齊修正
# ============================================================


def _graniteshares_fallback_product_rows():
    rows = []
    for ticker, reference_security, target, exposure in GRANITESHARES_FALLBACK_PRODUCTS:
        rows.append({
            "etf": ticker,
            "fund_name": f"GraniteShares {target.replace('-', '')} {'Long' if exposure == 'Long' else 'Short'} {reference_security} Daily ETF",
            "reference_security": reference_security,
            "target": target,
            "exposure": exposure,
            "reset_period": "Daily",
            "product_url": GRANITESHARES_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower()),
            "product_list_source": "graniteshares_official_fallback_20260801",
            "list_status": "",
        })
    return rows


def _graniteshares_card_text(anchor):
    """取得清單中單一 ETF 的最小產品卡文字，避免父層一次包含全部商品。"""
    best = ""
    node = anchor
    for _ in range(9):
        if node is None:
            break
        try:
            txt = clean_text(node.get_text(" ", strip=True))
        except Exception:
            txt = ""
        if (
            txt
            and "GraniteShares" in txt
            and "Daily ETF" in txt
            and len(txt) <= 1200
            and (not best or len(txt) < len(best))
        ):
            best = txt
        node = getattr(node, "parent", None)
    return best


def _parse_graniteshares_leveraged_product_list_html(html):
    """由 GraniteShares 官方 Leveraged 頁面動態解析目前商品並排除下市標記。"""
    soup = BeautifulSoup(html, "html.parser")
    products = {}

    for anchor in soup.find_all("a", href=True):
        href = clean_text(anchor.get("href"))
        m = re.search(r"/etfs/([a-z0-9][a-z0-9-]{0,12})/?(?:[?#].*)?$", href, flags=re.I)
        if not m:
            continue
        ticker = m.group(1).upper()
        if ticker in {"LEVERAGED", "YIELDBOOST", "GOLD", "COMMODITIES", "INCOME", "EQUITY"}:
            continue
        if not re.fullmatch(r"[A-Z0-9]{2,5}", ticker):
            continue
        if ticker in GRANITESHARES_EXCLUDED_TICKERS:
            continue

        card_text = _graniteshares_card_text(anchor)
        if not card_text or "GraniteShares" not in card_text or "Daily ETF" not in card_text:
            continue

        list_status = "Fund Delisting" if re.search(r"Fund\s+Delisting", card_text, flags=re.I) else ""
        if GRANITESHARES_EXCLUDE_DELISTING and list_status:
            continue

        exp_m = re.search(
            r"(?P<factor>\d+(?:\.\d+)?)x\s+(?P<side>long|short)\s+exposure\s+to\s+.*?\((?P<underlying>[A-Z0-9.\-]+)\)",
            card_text,
            flags=re.I,
        )
        if not exp_m:
            continue

        factor = clean_text(exp_m.group("factor"))
        side = clean_text(exp_m.group("side")).lower()
        reference_security = clean_text(exp_m.group("underlying")).upper()
        exposure = "Short" if side == "short" else "Long"
        target = f"-{factor}X" if exposure == "Short" else f"{factor}X"

        name_m = re.search(r"(GraniteShares\s+.+?Daily\s+ETF)", card_text, flags=re.I)
        fund_name = clean_text(name_m.group(1)) if name_m else f"GraniteShares {target} {reference_security} Daily ETF"

        products[ticker] = {
            "etf": ticker,
            "fund_name": fund_name,
            "reference_security": reference_security,
            "target": target,
            "exposure": exposure,
            "reset_period": "Daily",
            "product_url": urljoin(GRANITESHARES_LEVERAGED_PRODUCT_LIST_URL, href),
            "product_list_source": "graniteshares_official_leveraged_dynamic",
            "list_status": list_status,
        }

    return sorted(products.values(), key=lambda x: x["etf"])


def fetch_graniteshares_leveraged_product_list():
    errors = []
    try:
        r = http_get(GRANITESHARES_LEVERAGED_PRODUCT_LIST_URL, timeout=45, retries=3)
        products = _parse_graniteshares_leveraged_product_list_html(r.text)
        if len(products) >= GRANITESHARES_DYNAMIC_LIST_MIN_COUNT:
            return products, errors
        errors.append(
            f"GraniteShares 官方 Leveraged 頁僅解析到 {len(products)} 檔，"
            f"低於門檻 {GRANITESHARES_DYNAMIC_LIST_MIN_COUNT}；改用備援名單。"
        )
    except Exception as e:
        errors.append(f"GraniteShares 官方 Leveraged 清單讀取失敗：{e}；改用備援名單。")
    return sorted(_graniteshares_fallback_product_rows(), key=lambda x: x["etf"]), errors


def _graniteshares_money_to_float(value):
    s = clean_text(value).replace("$", "").replace(",", "")
    if not s or s.upper() in {"-", "--", "N/A", "NA", "TBD"}:
        return pd.NA
    m = re.fullmatch(r"([-+]?\d+(?:\.\d+)?)\s*([KMB]?)", s, flags=re.I)
    if not m:
        return safe_float(s)
    num = float(m.group(1))
    unit = m.group(2).upper()
    return num * {"": 1.0, "K": 1e3, "M": 1e6, "B": 1e9}.get(unit, 1.0)


def _graniteshares_parse_list_card_stats(card_text):
    text = clean_text(card_text)
    status = "Fund Delisting" if re.search(r"Fund\s+Delisting", text, flags=re.I) else ""
    amounts = re.findall(r"\$\s*[-+]?\d[\d,]*(?:\.\d+)?\s*[KMB]?", text, flags=re.I)
    nav = _graniteshares_money_to_float(amounts[0]) if amounts else pd.NA
    aum = _graniteshares_money_to_float(amounts[-1]) if len(amounts) >= 2 else pd.NA
    return {"list_nav": nav, "aum_usd": aum, "list_status": status, "list_card_text": text}


def _graniteshares_find_rendered_card_text(page, ticker):
    return page.evaluate(
        """
        (ticker) => {
          const target = ticker.toUpperCase();
          const links = Array.from(document.querySelectorAll('a[href]')).filter(a => {
            const href = (a.getAttribute('href') || '').toLowerCase();
            const txt = (a.innerText || '').trim().toUpperCase();
            return href.includes('/etfs/' + target.toLowerCase()) || txt === target;
          });
          let best = '';
          for (const a of links) {
            let node = a;
            for (let i = 0; i < 9 && node; i++, node = node.parentElement) {
              const text = (node.innerText || '').replace(/\\s+/g, ' ').trim();
              if (
                text.includes(target) && /GraniteShares/i.test(text) && /Daily ETF/i.test(text) &&
                text.length <= 1400 && (!best || text.length < best.length)
              ) best = text;
            }
          }
          return best;
        }
        """,
        ticker,
    ) or ""


def _graniteshares_collect_list_stats(page, products):
    stats = {}
    page.goto(
        GRANITESHARES_LEVERAGED_PRODUCT_LIST_URL,
        wait_until="domcontentloaded",
        timeout=GRANITESHARES_PAGE_LOAD_TIMEOUT_MS,
    )
    page.wait_for_timeout(2500)

    # 資料表由前端載入；若第一輪 AUM 尚未出現，再多等一次。
    for wait_round in range(2):
        stats.clear()
        aum_count = 0
        for product in products:
            ticker = clean_text(product.get("etf")).upper()
            card_text = _graniteshares_find_rendered_card_text(page, ticker)
            parsed = _graniteshares_parse_list_card_stats(card_text)
            stats[ticker] = parsed
            if not pd.isna(parsed.get("aum_usd", pd.NA)):
                aum_count += 1
        if aum_count >= max(5, len(products) // 3) or wait_round == 1:
            break
        page.wait_for_timeout(3500)
    return stats


def _graniteshares_number_after_label(text, label, percent=False):
    token = r"(?:--|-|N/?A|TBD|[-+]?\$?\s*\d[\d,]*(?:\.\d+)?)"
    suffix = r"\s*%?" if percent else ""
    m = re.search(rf"{label}\s+({token}){suffix}", text, flags=re.I)
    return _graniteshares_money_to_float(m.group(1)) if m else pd.NA


def _graniteshares_parse_rendered_product_text(body_text, product):
    text = clean_text(body_text)
    date_token = r"(?:[A-Za-z]{3,9}\s+\d{1,2},\s+20\d{2}|\d{1,2}/\d{1,2}/20\d{2}|20\d{2}[/-]\d{1,2}[/-]\d{1,2})"
    value_token = r"(?:--|-|N/?A|TBD|\$?\s*[-+]?\d[\d,]*(?:\.\d+)?)"

    def dated_field(label):
        patterns = [
            rf"{label}\s+as\s+of\s+(?P<date>{date_token})\s+(?P<value>{value_token})",
            rf"{label}\s+(?P<value>{value_token})\s+as\s+of\s+(?P<date>{date_token})",
        ]
        for pat in patterns:
            m = re.search(pat, text, flags=re.I)
            if m:
                return clean_text(m.group("date")), _graniteshares_money_to_float(m.group("value"))
        return "", pd.NA

    nav_date, nav = dated_field(r"NAV")
    if not nav_date:
        nav_date, nav = dated_field(r"Nav")
    close_date, closing = dated_field(r"Closing\s+Price")

    premium = _graniteshares_number_after_label(text, r"Premium/Discount", percent=True)
    spread = _graniteshares_number_after_label(text, r"30-Day\s+Median\s+bid/ask\s+spread", percent=True)
    inception_m = re.search(rf"Inception\s+Date\s+({date_token})", text, flags=re.I)

    title_m = re.search(r"#?\s*(GraniteShares\s+.+?Daily\s+ETF)", text, flags=re.I)
    factor_m = re.search(r"Leveraged\s+Factor\s+(-?\d+(?:\.\d+)?x)", text, flags=re.I)

    asof_raw = nav_date or close_date
    return {
        "asof_raw": asof_raw,
        "nav": nav,
        "closing_price": closing,
        "premium_discount_pct": premium,
        "median_bid_ask_spread_30d_pct": spread,
        "inception_date": clean_text(inception_m.group(1)) if inception_m else "",
        "fund_name": clean_text(title_m.group(1)) if title_m else clean_text(product.get("fund_name")),
        "leveraged_factor_raw": clean_text(factor_m.group(1)) if factor_m else "",
        "complete_ok": bool(parse_any_date_to_yyyymmdd(asof_raw)) and not pd.isna(nav) and not pd.isna(closing),
    }


def _graniteshares_read_rendered_product(page, product):
    ticker = clean_text(product.get("etf")).upper()
    url = clean_text(product.get("product_url")) or GRANITESHARES_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower())
    page.goto(url, wait_until="domcontentloaded", timeout=GRANITESHARES_PAGE_LOAD_TIMEOUT_MS)

    deadline = time.monotonic() + GRANITESHARES_FIELD_WAIT_TIMEOUT_MS / 1000.0
    best = {}
    while time.monotonic() < deadline:
        body_text = page.locator("body").inner_text(timeout=5000)
        parsed = _graniteshares_parse_rendered_product_text(body_text, product)
        try:
            h1_text = clean_text(page.locator("h1").first.inner_text(timeout=1500))
            if "GraniteShares" in h1_text and "ETF" in h1_text:
                parsed["fund_name"] = h1_text
        except Exception:
            pass
        best = parsed
        if parsed.get("complete_ok"):
            break
        page.wait_for_timeout(400)
    return best



def _graniteshares_extract_holdings_links_from_html(source_html, ticker):
    """從 GraniteShares 官方商品頁 HTML 找出每日 holdings XLS 連結。"""
    ticker = clean_text(ticker).lower()
    source = html_lib.unescape(str(source_html or "").replace("\\/", "/"))
    patterns = [
        rf"(?:href|url|downloadUrl)\s*[=:]\s*['\"](?P<url>[^'\"]*{re.escape(ticker)}_holdings_file_(?P<date>20\d{{6}})\.xls(?:\?[^'\"]*)?)['\"]",
        rf"(?P<url>https?://[^'\"\s<>]*{re.escape(ticker)}_holdings_file_(?P<date>20\d{{6}})\.xls(?:\?[^'\"\s<>]*)?)",
        rf"(?P<url>/media/[^'\"\s<>]*{re.escape(ticker)}_holdings_file_(?P<date>20\d{{6}})\.xls(?:\?[^'\"\s<>]*)?)",
    ]
    found = {}
    base_url = GRANITESHARES_PRODUCT_URL_TEMPLATE.format(ticker=ticker)
    for pat in patterns:
        for m in re.finditer(pat, source, flags=re.I):
            url = clean_text(m.group("url"))
            date_key = clean_text(m.group("date"))
            if url:
                found[urljoin(base_url, url)] = date_key
    return sorted(
        [{"url": url, "date": date_key} for url, date_key in found.items()],
        key=lambda x: x["date"],
        reverse=True,
    )


def _graniteshares_choose_holdings_link(links, snapshot_date):
    """
    只選擇檔名日期不晚於 snapshot_date 的官方 holdings XLS。

    GraniteShares 檔名中的 YYYYMMDD 才是 NAV/Share 所屬交易日；
    XLS 內 Position Date 通常是下一交易日的持倉日期，不能拿來當 meta_asof。
    """
    snapshot_date = normalize_date_input(snapshot_date)
    exact = [x for x in links if clean_text(x.get("date")) == snapshot_date]
    if exact:
        return exact[0]
    not_later = [
        x for x in links
        if clean_text(x.get("date")) and clean_text(x.get("date")) <= snapshot_date
    ]
    if not_later:
        return sorted(not_later, key=lambda x: x["date"], reverse=True)[0]
    # 嚴格避免拿未來檔案回填較早快照。
    return None


def _graniteshares_parse_excel_date(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return pd.Timestamp(value).date().strftime("%Y%m%d")
    if isinstance(value, (int, float)) and 20_000 <= float(value) <= 80_000:
        try:
            return (datetime(1899, 12, 30) + timedelta(days=float(value))).date().strftime("%Y%m%d")
        except Exception:
            pass
    return parse_any_date_to_yyyymmdd(value)


def _graniteshares_normalize_label(value):
    return re.sub(r"[^a-z0-9]", "", clean_text(value).lower())


def _graniteshares_find_label_value(raw, aliases, value_type="number"):
    """在 GraniteShares XLS 的 key/value 區域搜尋標籤右側或下方值。"""
    aliases = {_graniteshares_normalize_label(x) for x in aliases}
    rows, cols = raw.shape
    for r in range(rows):
        for c in range(cols):
            if _graniteshares_normalize_label(raw.iat[r, c]) not in aliases:
                continue
            candidates = []
            for cc in range(c + 1, min(cols, c + 8)):
                candidates.append(raw.iat[r, cc])
            for rr in range(r + 1, min(rows, r + 7)):
                candidates.append(raw.iat[rr, c])
                for cc in range(c + 1, min(cols, c + 5)):
                    candidates.append(raw.iat[rr, cc])
            for value in candidates:
                parsed = (
                    _graniteshares_parse_excel_date(value)
                    if value_type == "date"
                    else safe_float(value)
                )
                if value_type == "date":
                    if parsed:
                        return parsed
                elif not pd.isna(parsed):
                    return parsed
    return None if value_type == "date" else pd.NA


def _graniteshares_parse_holdings_xls(content, ticker, url=""):
    """解析官方 holdings XLS 的 Position Date、NAV/Share、Shares Outstanding。"""
    raw = _read_excel_or_html_flexible(content)
    position_date = _graniteshares_find_label_value(
        raw, ["Position Date", "As Of Date", "As of"], value_type="date"
    )
    nav = _graniteshares_find_label_value(
        raw, ["NAV/Share", "NAV Share", "NAV per Share", "NAV"], value_type="number"
    )
    shares = _graniteshares_find_label_value(
        raw, ["Shares Outstanding", "Share Outstanding"], value_type="number"
    )

    if not position_date:
        m = re.search(r"_holdings_file_(20\d{6})\.xls", clean_text(url), flags=re.I)
        if m:
            position_date = m.group(1)

    if pd.isna(nav) or pd.isna(shares):
        preview = " | ".join(
            clean_text(x) for x in raw.astype(str).values.flatten().tolist()[:100]
        )
        raise RuntimeError(
            f"GraniteShares {ticker} holdings XLS 未解析到 NAV/Share 或 Shares Outstanding；"
            f"nav={nav}, shares={shares}, preview={preview[:700]}"
        )

    return {
        "position_date": position_date or "",
        "nav": float(nav),
        "shares_outstanding": float(shares),
        "aum_usd": float(nav) * float(shares),
        "holdings_url": clean_text(url),
        "source": "graniteshares_official_holdings_xls",
    }


def _graniteshares_fetch_holdings_xls(product, snapshot_date):
    ticker = clean_text(product.get("etf")).upper()
    product_url = clean_text(product.get("product_url")) or GRANITESHARES_PRODUCT_URL_TEMPLATE.format(
        ticker=ticker.lower()
    )
    page_html = ""
    request_error = ""
    try:
        page_response = http_get(product_url, timeout=45, retries=3)
        page_html = page_response.text
    except Exception as exc:
        request_error = str(exc)

    links = _graniteshares_extract_holdings_links_from_html(page_html, ticker)
    if not links:
        try:
            from curl_cffi import requests as curl_requests

            curl_response = curl_requests.get(
                product_url,
                impersonate="chrome",
                timeout=45,
                allow_redirects=True,
                headers={"Accept-Language": "en-US,en;q=0.9"},
            )
            curl_response.raise_for_status()
            page_html = curl_response.text
            links = _graniteshares_extract_holdings_links_from_html(page_html, ticker)
        except Exception as exc:
            if request_error:
                request_error += f"；curl_cffi={exc}"
            else:
                request_error = f"curl_cffi={exc}"

    chosen = _graniteshares_choose_holdings_link(links, snapshot_date)
    if not chosen:
        detail = f"；{request_error}" if request_error else ""
        raise RuntimeError(
            f"GraniteShares {ticker} 官方商品頁找不到 holdings XLS 連結{detail}。"
        )

    file_response = http_get(
        chosen["url"],
        timeout=GRANITESHARES_HOLDINGS_XLS_TIMEOUT,
        retries=GRANITESHARES_HOLDINGS_XLS_MAX_RETRIES,
    )
    parsed = _graniteshares_parse_holdings_xls(
        file_response.content, ticker, chosen["url"]
    )
    # v3.8.45：檔名日期是 NAV/Share 的實際交易日；Position Date 另行保留。
    holdings_file_date = clean_text(chosen.get("date"))
    parsed["holdings_url_date"] = holdings_file_date
    parsed["nav_date"] = holdings_file_date
    return parsed


def _graniteshares_yahoo_close_for_date(ticker, snapshot_date):
    """只在官方商品頁無法渲染 Market Price 時，補同日 Yahoo raw close。"""
    if not GRANITESHARES_USE_YAHOO_MARKET_PRICE_FALLBACK:
        return {"closing_price": pd.NA, "market_date": "", "source": ""}

    snapshot_date = normalize_date_input(snapshot_date)
    target = datetime.strptime(snapshot_date, "%Y%m%d").date()
    utc = ZoneInfo("UTC")
    period1 = int(
        datetime.combine(target - timedelta(days=5), datetime.min.time(), tzinfo=utc).timestamp()
    )
    period2 = int(
        datetime.combine(target + timedelta(days=5), datetime.min.time(), tzinfo=utc).timestamp()
    )
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    params = {
        "period1": period1,
        "period2": period2,
        "interval": "1d",
        "events": "history",
        "includeAdjustedClose": "true",
    }
    r = http_get(
        url,
        params=params,
        timeout=GRANITESHARES_YAHOO_TIMEOUT,
        retries=GRANITESHARES_YAHOO_MAX_RETRIES,
    )
    data = r.json()
    result = ((data.get("chart") or {}).get("result") or [None])[0] or {}
    timestamps = result.get("timestamp") or []
    closes = (((result.get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
    market_tz = ZoneInfo("America/New_York")
    for ts, close in zip(timestamps, closes):
        if close is None:
            continue
        market_date = datetime.fromtimestamp(int(ts), tz=utc).astimezone(market_tz).date()
        if market_date == target:
            return {
                "closing_price": float(close),
                "market_date": market_date.strftime("%Y/%m/%d"),
                "source": "yahoo_chart_exact_date_fallback",
            }
    return {
        "closing_price": pd.NA,
        "market_date": "",
        "source": "yahoo_chart_exact_date_fallback_missing",
    }


def _build_graniteshares_row(
    product,
    snapshot_date,
    rendered=None,
    official_xls=None,
    yahoo_market=None,
    fetch_error="",
):
    snapshot_date = normalize_date_input(snapshot_date)
    expected_iso = yyyymmdd_to_iso(snapshot_date)
    ticker = clean_text(product.get("etf")).upper()
    rendered = dict(rendered or {})
    official_xls = dict(official_xls or {})
    yahoo_market = dict(yahoo_market or {})
    product_url = clean_text(product.get("product_url")) or GRANITESHARES_PRODUCT_URL_TEMPLATE.format(
        ticker=ticker.lower()
    )

    # GraniteShares holdings 檔名日期是 NAV/Share 所屬交易日；
    # XLS 內 Position Date 是下一交易日持倉日期，僅供檢視。
    holdings_file_date_key = clean_text(
        official_xls.get("nav_date") or official_xls.get("holdings_url_date")
    )
    position_date_key = clean_text(official_xls.get("position_date"))
    rendered_date_key = parse_any_date_to_yyyymmdd(rendered.get("asof_raw"))
    asof_key = holdings_file_date_key or rendered_date_key or ""
    meta_asof = yyyymmdd_to_iso(asof_key) if asof_key else ""
    position_date_iso = yyyymmdd_to_iso(position_date_key) if position_date_key else ""

    nav = official_xls.get("nav", pd.NA)
    nav_source = "graniteshares_official_holdings_xls"
    if pd.isna(nav):
        nav = rendered.get("nav", pd.NA)
        nav_source = "graniteshares_official_product_page_playwright"

    shares = official_xls.get("shares_outstanding", pd.NA)
    aum = official_xls.get("aum_usd", pd.NA)
    if pd.isna(aum) and not pd.isna(nav) and not pd.isna(shares):
        aum = float(nav) * float(shares)

    # 官方商品頁價格只有在日期與 holdings 檔名 NAV date 完全一致時才接受。
    rendered_close = rendered.get("closing_price", pd.NA)
    rendered_date_matches = bool(
        rendered_date_key and asof_key and rendered_date_key == asof_key
    )
    closing = rendered_close if rendered_date_matches else pd.NA
    market_price_source = (
        "graniteshares_official_product_page_playwright"
        if not pd.isna(closing)
        else ""
    )
    market_date = yyyymmdd_to_iso(rendered_date_key) if rendered_date_matches else ""
    if pd.isna(closing) and not pd.isna(yahoo_market.get("closing_price", pd.NA)):
        closing = yahoo_market.get("closing_price")
        market_price_source = clean_text(yahoo_market.get("source")) or "yahoo_chart_exact_date_fallback"
        market_date = clean_text(yahoo_market.get("market_date"))

    premium = (
        rendered.get("premium_discount_pct", pd.NA)
        if rendered_date_matches
        else pd.NA
    )
    premium_source = (
        "graniteshares_official_product_page_playwright"
        if not pd.isna(premium)
        else ""
    )
    premium_usd = pd.NA
    if not pd.isna(closing) and not pd.isna(nav):
        premium_usd = float(closing) - float(nav)
    if pd.isna(premium) and not pd.isna(closing) and not pd.isna(nav) and float(nav) != 0:
        premium = (float(closing) - float(nav)) / float(nav) * 100
        premium_source = "derived_market_price_minus_official_nav"

    date_check = "error"
    if asof_key:
        date_check = (
            f"matched:{meta_asof}"
            if asof_key == snapshot_date
            else f"mismatch:expected={expected_iso},official={meta_asof}"
        )

    note_parts = []
    if asof_key:
        note_parts.append(
            f"GraniteShares 官方 holdings 檔名 NAV date={meta_asof}。"
        )
    else:
        note_parts.append("GraniteShares 官方 holdings XLS 未解析到有效檔名日期。")
    if position_date_iso:
        note_parts.append(
            f"XLS Position Date={position_date_iso}（下一交易日持倉日期，僅供檢視）。"
        )
    if not pd.isna(shares):
        note_parts.append("Shares Outstanding 取自 GraniteShares 官方 holdings XLS。")
    if not pd.isna(aum):
        note_parts.append("AUM 使用官方 NAV/Share × 官方 Shares Outstanding 計算。")
    if market_price_source.startswith("yahoo"):
        note_parts.append(
            f"官方商品頁價格在 Colab 未渲染，Closing Price 使用 Yahoo 同日未調整收盤價補值（{market_date}）。"
        )
    if fetch_error:
        note_parts.append(f"抓取錯誤：{fetch_error}")

    missing = [
        field
        for field, value in [
            ("meta_asof", meta_asof),
            ("nav", nav),
            ("closing_price", closing),
            ("aum_usd", aum),
            ("shares_outstanding", shares),
        ]
        if (field == "meta_asof" and not clean_text(value))
        or (field != "meta_asof" and pd.isna(value))
    ]
    if missing:
        note_parts.append("缺少欄位：" + ", ".join(missing) + "。")

    holdings_url = clean_text(official_xls.get("holdings_url"))
    source_parts = ["graniteshares_official_holdings_xls"]
    if market_price_source:
        source_parts.append(market_price_source)

    return {
        "etf": ticker,
        "issuer": "GraniteShares",
        "snapshot_date": snapshot_date,
        "meta_asof": meta_asof,
        "fund_name": clean_text(rendered.get("fund_name")) or clean_text(product.get("fund_name")),
        "reference_security": clean_text(product.get("reference_security")),
        "target": clean_text(product.get("target")),
        "exposure": clean_text(product.get("exposure")),
        "reset_period": clean_text(product.get("reset_period")) or "Daily",
        "inception_date": clean_text(rendered.get("inception_date")),
        "options_available": "",
        "nav": nav,
        "closing_price": closing,
        "premium_discount_usd": premium_usd,
        "premium_discount_pct": premium,
        "median_bid_ask_spread_30d_pct": rendered.get(
            "median_bid_ask_spread_30d_pct", pd.NA
        ),
        "aum_usd": aum,
        "shares_outstanding": shares,
        "holdings_csv_shares_outstanding": shares,
        "nav_source": nav_source,
        "market_price_source": market_price_source,
        "aum_source": (
            "derived_graniteshares_official_nav_times_official_shares"
            if not pd.isna(aum)
            else ""
        ),
        "premium_discount_source": premium_source,
        "shares_outstanding_source": (
            "graniteshares_official_holdings_xls" if not pd.isna(shares) else ""
        ),
        "shares_date_check": date_check,
        # Position Date 是下一交易日持倉日期；NAV/價格日期另由 holdings_file_date 表示。
        "holdings_file_date": meta_asof,
        "holdings_csv_asof": position_date_iso,
        "holdings_csv_asof_source": (
            "graniteshares_official_holdings_xls_Position_Date"
            if position_date_iso
            else ""
        ),
        "holdings_csv_trade_date_raw": position_date_iso,
        "expected_meta_asof": expected_iso,
        "product_page_asof_raw": clean_text(rendered.get("asof_raw")),
        "official_page_date_check": date_check,
        "holdings_csv_url": holdings_url,
        "product_list_source": clean_text(product.get("product_list_source")),
        "list_status": clean_text(product.get("list_status")),
        "product_url": product_url,
        "meta_source": "+".join(dict.fromkeys(source_parts)),
        "source_url": holdings_url or product_url,
        "note": " ".join(note_parts),
        "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
    }


def _graniteshares_row_needs_retry(row):
    return clean_text(row.get("official_page_date_check")) == "error" or any(
        pd.isna(row.get(column, pd.NA))
        for column in ["nav", "closing_price", "shares_outstanding"]
    )


def fetch_graniteshares_leveraged_snapshot(snapshot_date):
    """抓取 GraniteShares 官方目前全部有效槓桿／反向 ETF。"""
    snapshot_date = normalize_date_input(snapshot_date)
    products, errors = fetch_graniteshares_leveraged_product_list()
    products = [
        product
        for product in products
        if clean_text(product.get("etf")).upper() not in GRANITESHARES_EXCLUDED_TICKERS
    ]

    rendered_by_ticker = {}
    render_error_by_ticker = {}

    # 官方商品頁畫面可選擇作為 Market Price／Premium-Discount 第一優先。
    # v3.8.45 預設關閉，因 Colab 商品頁可能停留在 --；核心資料使用官方 XLS 檔名 NAV date。
    if GRANITESHARES_USE_PRODUCT_PAGE_PLAYWRIGHT:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as playwright:
                browser = _tradr_launch_playwright_browser(playwright)
                context = browser.new_context(
                    user_agent=SESSION.headers.get("User-Agent", "Mozilla/5.0"),
                    locale="en-US",
                    viewport={"width": 1440, "height": 1100},
                )
                context.route(
                    "**/*",
                    lambda route: route.abort()
                    if route.request.resource_type in {"image", "media", "font"}
                    else route.continue_(),
                )
                page = context.new_page()
                total = len(products)
                rendered_complete = 0

                for index, product in enumerate(products, start=1):
                    ticker = clean_text(product.get("etf")).upper()
                    try:
                        rendered = _graniteshares_read_rendered_product(page, product)
                        rendered_by_ticker[ticker] = rendered
                        if rendered.get("complete_ok"):
                            rendered_complete += 1
                    except Exception as exc:
                        rendered_by_ticker[ticker] = {}
                        render_error_by_ticker[ticker] = str(exc)

                    if GRANITESHARES_SHOW_PROGRESS and (
                        index == 1 or index % 5 == 0 or index == total
                    ):
                        print(
                            f"GraniteShares 官方商品頁：{index}/{total}，"
                            f"畫面完整 {rendered_complete}/{total}"
                        )
                    page.wait_for_timeout(GRANITESHARES_REQUEST_DELAY_MS)

                context.close()
                browser.close()
        except Exception as exc:
            errors.append(
                f"GraniteShares Playwright 啟動或執行失敗：{exc}；"
                "仍繼續使用官方 holdings XLS。"
            )

    # 官方 holdings XLS：檔名 NAV date / Position Date / NAV / Shares。
    official_xls_by_ticker = {}
    xls_error_by_ticker = {}
    with ThreadPoolExecutor(max_workers=GRANITESHARES_HOLDINGS_MAX_WORKERS) as executor:
        future_map = {
            executor.submit(_graniteshares_fetch_holdings_xls, product, snapshot_date): clean_text(
                product.get("etf")
            ).upper()
            for product in products
        }
        completed = 0
        successful = 0
        for future in as_completed(future_map):
            ticker = future_map[future]
            completed += 1
            try:
                official_xls_by_ticker[ticker] = future.result()
                successful += 1
            except Exception as exc:
                xls_error_by_ticker[ticker] = str(exc)

            if GRANITESHARES_SHOW_PROGRESS and (
                completed == 1 or completed % 5 == 0 or completed == len(future_map)
            ):
                print(
                    f"GraniteShares 官方 holdings XLS：{completed}/{len(future_map)}，"
                    f"成功 {successful}/{len(future_map)}"
                )

    # 官方頁無 Closing Price 時，依 holdings 檔名 NAV date 補 Yahoo 完全同日 raw close。
    yahoo_by_ticker = {}
    yahoo_error_by_ticker = {}
    need_yahoo = []
    for product in products:
        ticker = clean_text(product.get("etf")).upper()
        rendered_row = rendered_by_ticker.get(ticker, {})
        rendered_close = rendered_row.get("closing_price", pd.NA)
        rendered_date = parse_any_date_to_yyyymmdd(rendered_row.get("asof_raw"))
        official_date = clean_text(
            official_xls_by_ticker.get(ticker, {}).get("nav_date")
            or official_xls_by_ticker.get(ticker, {}).get("holdings_url_date")
        )
        rendered_is_same_day = bool(
            official_date and rendered_date and rendered_date == official_date
        )
        # Yahoo 必須與 holdings 檔名 NAV date 完全同日；不能使用下一交易日 Position Date。
        if (pd.isna(rendered_close) or not rendered_is_same_day) and official_date:
            need_yahoo.append((ticker, official_date))

    if need_yahoo and GRANITESHARES_USE_YAHOO_MARKET_PRICE_FALLBACK:
        with ThreadPoolExecutor(max_workers=min(6, len(need_yahoo))) as executor:
            future_map = {
                executor.submit(
                    _graniteshares_yahoo_close_for_date, ticker, official_date
                ): ticker
                for ticker, official_date in need_yahoo
            }
            completed = 0
            successful = 0
            for future in as_completed(future_map):
                ticker = future_map[future]
                completed += 1
                try:
                    yahoo_by_ticker[ticker] = future.result()
                    if not pd.isna(
                        yahoo_by_ticker[ticker].get("closing_price", pd.NA)
                    ):
                        successful += 1
                except Exception as exc:
                    yahoo_error_by_ticker[ticker] = str(exc)

                if GRANITESHARES_SHOW_PROGRESS and (
                    completed == 1
                    or completed % 10 == 0
                    or completed == len(future_map)
                ):
                    print(
                        f"GraniteShares Yahoo 同日收盤補值：{completed}/{len(future_map)}，"
                        f"成功 {successful}/{len(future_map)}"
                    )

    rows = []
    for product in products:
        ticker = clean_text(product.get("etf")).upper()
        error_parts = []
        if render_error_by_ticker.get(ticker):
            error_parts.append("官方頁畫面=" + render_error_by_ticker[ticker])
        if xls_error_by_ticker.get(ticker):
            error_parts.append("官方 XLS=" + xls_error_by_ticker[ticker])
        if yahoo_error_by_ticker.get(ticker):
            error_parts.append("Yahoo 收盤=" + yahoo_error_by_ticker[ticker])

        row = _build_graniteshares_row(
            product,
            snapshot_date,
            rendered=rendered_by_ticker.get(ticker, {}),
            official_xls=official_xls_by_ticker.get(ticker, {}),
            yahoo_market=yahoo_by_ticker.get(ticker, {}),
            fetch_error="；".join(error_parts),
        )
        rows.append(row)

        check = clean_text(row.get("official_page_date_check"))
        if check == "error":
            errors.append(
                f"GraniteShares {ticker} 官方 holdings XLS 缺少有效日期或核心資料。"
            )
        elif check.startswith("mismatch:"):
            errors.append(f"GraniteShares {ticker} {check}")
        if pd.isna(row.get("closing_price", pd.NA)):
            errors.append(
                f"GraniteShares {ticker} 缺少同日 Closing Price，Premium/Discount 保留空值。"
            )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("etf").reset_index(drop=True)

    if GRANITESHARES_SHOW_PROGRESS:
        complete = sum(not _graniteshares_row_needs_retry(row) for row in rows)
        failed = [row["etf"] for row in rows if _graniteshares_row_needs_retry(row)]
        if failed:
            print(
                f"GraniteShares 官方資料最終：完整 {complete}/{len(rows)}；"
                f"仍缺欄位：{', '.join(failed)}"
            )
        else:
            print(
                f"GraniteShares 官方資料最終：完整 {complete}/{len(rows)}；全部完成"
            )

    return df, errors


def fetch_roundhill_leveraged_snapshot(snapshot_date):
    """抓取 Roundhill DailyNAV 中指定的槓桿 ETF；v3.8.41 僅保留 MAGX。"""
    snapshot_date = normalize_date_input(snapshot_date)
    expected_iso = yyyymmdd_to_iso(snapshot_date)
    rows = []
    errors = []

    try:
        nav_df, _ = _fetch_roundhill_daily_nav_table()
        daily_nav_error = None
    except Exception as e:
        nav_df = pd.DataFrame()
        daily_nav_error = e

    for ticker in ROUNDHILL_LEVERAGED_ETFS:
        info = ROUNDHILL_LEVERAGED_PRODUCTS[ticker]
        product_url = info["product_url"]
        row = {
            "etf": ticker,
            "issuer": "Roundhill",
            "snapshot_date": snapshot_date,
            "meta_asof": "",
            "fund_name": info["fund_name"],
            "reference_security": info["reference_security"],
            "target": info["target"],
            "exposure": info["exposure"],
            "reset_period": info["reset_period"],
            "inception_date": info["inception_date"],
            "options_available": info["options_available"],
            "nav": pd.NA,
            "closing_price": pd.NA,
            "premium_discount_usd": pd.NA,
            "premium_discount_pct": pd.NA,
            "median_bid_ask_spread_30d_pct": pd.NA,
            "aum_usd": pd.NA,
            "shares_outstanding": pd.NA,
            "holdings_csv_shares_outstanding": pd.NA,
            "nav_source": "",
            "market_price_source": "",
            "aum_source": "",
            "premium_discount_source": "",
            "shares_outstanding_source": "",
            "shares_date_check": "",
            "holdings_csv_asof": "",
            "holdings_csv_asof_source": "",
            "holdings_csv_trade_date_raw": "",
            "expected_meta_asof": expected_iso,
            "product_page_asof_raw": "",
            "official_page_date_check": "",
            "holdings_csv_url": "",
            "product_list_source": "roundhill_official_selected_leveraged_etfs",
            "product_url": product_url,
            "meta_source": "",
            "source_url": "",
            "note": "",
            "roundhill_official_meta_asof": "",
            "roundhill_weekend_mapped_to_friday": False,
            "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }

        try:
            if daily_nav_error is not None:
                raise RuntimeError(f"Roundhill 官方 DailyNAV CSV 抓取失敗：{daily_nav_error}")
            navrow, _ = _find_roundhill_nav_row(nav_df, ticker)
            dval = _roundhill_nav_value(navrow, nav_df, ["Rate Date", "RateDate", "NAV Date", "Date"])
            rate_date = _parse_roundhill_date_value(dval)
            if not rate_date:
                raise RuntimeError(f"DailyNAV 找不到有效 Rate Date：{dval}")

            effective_rate_date = _roundhill_effective_asof_date(rate_date)
            rate_key = effective_rate_date.strftime("%Y%m%d")
            row["roundhill_official_meta_asof"] = rate_date.strftime("%Y/%m/%d")
            row["roundhill_weekend_mapped_to_friday"] = bool(rate_date != effective_rate_date)
            row["meta_asof"] = effective_rate_date.strftime("%Y/%m/%d")
            row["product_page_asof_raw"] = clean_text(dval)

            official_name = clean_text(_roundhill_nav_value(navrow, nav_df, ["Fund Name", "FundName", "Name"]))
            if official_name:
                row["fund_name"] = official_name

            row["nav"] = safe_float(_roundhill_nav_value(navrow, nav_df, ["NAV", "Net Asset Value"]))
            row["closing_price"] = safe_float(_roundhill_nav_value(
                navrow, nav_df, ["Market Price", "Closing Price", "MarketPrice", "ClosingPrice"]
            ))
            row["aum_usd"] = safe_float(_roundhill_nav_value(
                navrow, nav_df, ["Net Assets", "NetAssets", "AUM", "Assets Under Management"]
            ))
            row["shares_outstanding"] = safe_float(_roundhill_nav_value(
                navrow, nav_df, ["Shares Outstanding", "SharesOutstanding", "Outstanding Shares"]
            ))
            row["premium_discount_pct"] = safe_float(_roundhill_nav_value(
                navrow, nav_df,
                ["Premium/Discount Percentage", "Premium Discount Percentage", "Premium/Discount %", "Premium Discount %", "Premium/Discount"]
            ))
            row["median_bid_ask_spread_30d_pct"] = safe_float(_roundhill_nav_value(
                navrow, nav_df,
                ["Median 30 Day Spread Percentage", "Median 30-Day Spread Percentage", "30 Day Median Bid/Ask Spread Percentage", "30-Day Median Bid/Ask Spread"]
            ))
            row["nav_source"] = "roundhill_daily_nav_csv"
            row["market_price_source"] = "roundhill_daily_nav_csv"
            row["aum_source"] = "roundhill_daily_nav_csv"
            row["premium_discount_source"] = "roundhill_daily_nav_csv"
            row["shares_outstanding_source"] = "roundhill_daily_nav_csv"
            row["meta_source"] = "roundhill_daily_nav_csv"
            row["source_url"] = ROUNDHILL_DAILY_NAV_URL

            if (
                pd.isna(row["shares_outstanding"])
                and not pd.isna(row["aum_usd"])
                and not pd.isna(row["nav"])
                and float(row["nav"]) != 0
            ):
                row["shares_outstanding"] = float(row["aum_usd"]) / float(row["nav"])
                row["shares_outstanding_source"] = "derived_roundhill_aum_div_nav"

            row["official_page_date_check"] = (
                f"matched:{row['meta_asof']}" if rate_key == snapshot_date
                else f"mismatch:expected={expected_iso},official={row['meta_asof']}"
            )
            row["shares_date_check"] = row["official_page_date_check"]

            if not pd.isna(row["closing_price"]) and not pd.isna(row["nav"]):
                row["premium_discount_usd"] = float(row["closing_price"]) - float(row["nav"])
            if (
                pd.isna(row["premium_discount_pct"])
                and not pd.isna(row["closing_price"])
                and not pd.isna(row["nav"])
                and float(row["nav"]) != 0
            ):
                row["premium_discount_pct"] = (
                    (float(row["closing_price"]) - float(row["nav"])) / float(row["nav"]) * 100
                )
                row["premium_discount_source"] = "derived_official_market_price_minus_nav"

            notes = [
                f"Roundhill DailyNAV official As of={row['roundhill_official_meta_asof']}；"
                f"effective As of={row['meta_asof']}"
                + ("（週末映射到前一個週五）" if row["roundhill_weekend_mapped_to_friday"] else "")
                + "。"
            ]
            if rate_key != snapshot_date:
                notes.append(f"effective 官方日期與合併快照日期不同：expected={expected_iso}, actual={row['meta_asof']}。")
                errors.append(f"Roundhill {ticker} " + notes[-1])
            missing = [c for c in ["nav", "closing_price", "aum_usd", "shares_outstanding"] if pd.isna(row[c])]
            if missing:
                notes.append("官方來源缺少欄位：" + ", ".join(missing) + "。")
                errors.append(f"Roundhill {ticker} 官方來源缺少欄位：{', '.join(missing)}")
            row["note"] = " ".join(notes)

        except Exception as e:
            source_prefix = "roundhill_daily_nav_csv_error"
            row["nav_source"] = source_prefix
            row["market_price_source"] = source_prefix
            row["aum_source"] = source_prefix
            row["premium_discount_source"] = source_prefix
            row["shares_outstanding_source"] = source_prefix
            row["meta_source"] = source_prefix
            row["source_url"] = ROUNDHILL_DAILY_NAV_URL
            row["official_page_date_check"] = "error"
            row["shares_date_check"] = "error"
            row["note"] = str(e)
            errors.append(f"Roundhill {ticker} 槓桿 ETF 資料抓取失敗：{e}")

        rows.append(row)

    return pd.DataFrame(rows), errors


# ============================================================
# 4E. v3.8.12 最小改動：TradR 槓桿 ETF 全產品清單 / 最新 NAV 資料
# ============================================================


def _flatten_html_columns(columns):
    out = []
    for c in columns:
        if isinstance(c, tuple):
            c = " ".join(clean_text(x) for x in c if clean_text(x) and clean_text(x).lower() != "nan")
        out.append(clean_text(c))
    return out


def _standardize_tradr_product_table(df):
    df = df.copy()
    df.columns = _flatten_html_columns(df.columns)
    mapping = {}
    for c in df.columns:
        low = clean_text(c).lower()
        norm = re.sub(r"[^a-z0-9]+", "", low)
        if norm == "ticker" or norm.endswith("ticker"):
            mapping[c] = "etf"
        elif "fundname" in norm or norm == "name":
            mapping[c] = "fund_name"
        elif "referencesecurity" in norm or norm in ["security", "reference"]:
            mapping[c] = "reference_security"
        elif norm in ["target", "targetleverage", "leverage"]:
            mapping[c] = "target"
        elif norm in ["exposure", "direction"]:
            mapping[c] = "exposure"
        elif "resetperiod" in norm or norm == "reset":
            mapping[c] = "reset_period"
        elif "inception" in norm:
            mapping[c] = "inception_date"
        elif "option" in norm:
            mapping[c] = "options_available"
    df = df.rename(columns=mapping)

    expected = [
        "etf", "fund_name", "reference_security", "target", "exposure",
        "reset_period", "inception_date", "options_available",
    ]
    for c in expected:
        if c not in df.columns:
            df[c] = ""
    df = df[expected].copy()
    for c in expected:
        df[c] = df[c].apply(clean_text)
    df["etf"] = df["etf"].str.upper().str.extract(r"([A-Z][A-Z0-9]{1,5})", expand=False).fillna("")
    df = df[df["etf"].str.match(r"^[A-Z][A-Z0-9]{1,5}$", na=False)].copy()
    df = df.drop_duplicates("etf", keep="first").sort_values("etf").reset_index(drop=True)
    df["product_url"] = df["etf"].apply(lambda x: TRADR_PRODUCT_URL_TEMPLATE.format(ticker=x.lower()))
    df["nav_url"] = df["etf"].apply(lambda x: TRADR_NAV_URL_TEMPLATE.format(ticker=x.lower()))
    return df


def fetch_tradr_product_list():
    errors = []
    try:
        r = http_get(TRADR_PRODUCT_LIST_URL, timeout=40, retries=3)

        # 第一優先：官方頁面產品表。
        try:
            tables = pd.read_html(io.StringIO(r.text))
        except Exception as e:
            tables = []
            errors.append(f"pd.read_html 失敗：{e}")

        for table in tables:
            cols = " ".join(_flatten_html_columns(table.columns)).lower()
            if "ticker" in cols and ("fund name" in cols or "fundname" in re.sub(r"[^a-z]", "", cols)):
                out = _standardize_tradr_product_table(table)
                if len(out) >= 10:
                    out["product_list_source"] = "tradr_official_html_table"
                    return out, errors

        # 第二優先：直接解析 tr/td，避免 pandas 因前端表格屬性變動而失敗。
        soup = BeautifulSoup(r.text, "html.parser")
        rows = []
        for tr in soup.find_all("tr"):
            cells = [clean_text(x.get_text(" ")) for x in tr.find_all(["th", "td"])]
            if len(cells) < 6:
                continue
            ticker = clean_text(cells[0]).upper()
            if not re.fullmatch(r"[A-Z][A-Z0-9]{1,5}", ticker):
                continue
            cells = cells + [""] * (8 - len(cells))
            rows.append(cells[:8])
        if rows:
            raw = pd.DataFrame(rows, columns=[
                "etf", "fund_name", "reference_security", "target", "exposure",
                "reset_period", "inception_date", "options_available",
            ])
            out = _standardize_tradr_product_table(raw)
            if len(out) >= 10:
                out["product_list_source"] = "tradr_official_html_rows"
                return out, errors

        errors.append("官方 /etfs 頁面未解析到有效產品表，改用程式內建 fallback。")
    except Exception as e:
        errors.append(f"TradR 官方產品表讀取失敗：{e}")

    fallback = pd.DataFrame(TRADR_FALLBACK_PRODUCTS, columns=[
        "etf", "fund_name", "reference_security", "target", "exposure",
        "reset_period", "inception_date", "options_available",
    ])
    fallback = _standardize_tradr_product_table(fallback)
    fallback["product_list_source"] = "tradr_fallback_20260725"
    return fallback, errors


def _tradr_valid_value(x):
    s = clean_text(x)
    return bool(s and s.upper() not in ["TBD", "N/A", "NA", "NONE", "NULL", "XX/XX/XXXX", "00/00/0000"])


def _tradr_scaled_value(number_text, unit_text=""):
    """將 12,490,000、12.49M、227.3B 等官方頁面數值統一轉為實際值。"""
    v = safe_float(number_text)
    if pd.isna(v):
        return pd.NA
    unit = clean_text(unit_text).upper()
    scale = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(unit, 1)
    return float(v) * scale


def _tradr_extract_value_before_label(text, label, is_pct=False, is_money=False, is_scaled=False):
    label_re = re.escape(label)
    if is_pct:
        pattern = rf"([-+]?\d[\d,]*(?:\.\d+)?)\s*%\s*{label_re}"
    elif is_money:
        pattern = rf"\$\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*([KMB]?)\s*{label_re}"
    elif is_scaled:
        pattern = rf"([-+]?\d[\d,]*(?:\.\d+)?)\s*([KMB]?)\s*{label_re}"
    else:
        pattern = rf"([-+]?\d[\d,]*(?:\.\d+)?)\s*{label_re}"
    m = re.search(pattern, text, flags=re.I)
    if not m:
        return pd.NA
    if is_money or is_scaled:
        return _tradr_scaled_value(m.group(1), m.group(2))
    return safe_float(m.group(1))


def _tradr_parse_nav_html(html, source_url, visible_text=""):
    """
    解析 TradR 商品頁內官方 NAV iframe。

    requests 取得的 iframe 有時仍是 TBD；Selenium 讀取完成後會把已渲染 body text
    透過 visible_text 一併交給本函式，因此兩種路徑共用同一套解析規則。
    """
    soup = BeautifulSoup(html or "", "html.parser")
    pieces = [clean_text(visible_text), soup.get_text(" ")]
    for tag in soup.find_all(["meta", "script"]):
        if tag.name == "meta":
            pieces.append(clean_text(tag.get("content", "")))
        else:
            pieces.append(tag.get_text(" ", strip=False))
    text = clean_text(" ".join(x for x in pieces if clean_text(x)))

    row = {
        "meta_asof": "",
        "nav": pd.NA,
        "closing_price": pd.NA,
        "premium_discount_usd": pd.NA,
        "premium_discount_pct": pd.NA,
        "median_bid_ask_spread_30d_pct": pd.NA,
        "aum_usd": pd.NA,
        "shares_outstanding": pd.NA,
        "meta_source": "tradr_product_page_iframe_http",
        "shares_outstanding_source": "tradr_product_page_iframe_http",
        "source_url": source_url,
        "note": "",
    }

    # 支援 07/21/2026、2026-07-21、July 21, 2026 等官方顯示格式。
    date_patterns = [
        r"As\s+of\s+(\d{1,2}/\d{1,2}/20\d{2})",
        r"As\s+of\s+(20\d{2}[/-]\d{1,2}[/-]\d{1,2})",
        r"As\s+of\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})",
    ]
    for pat in date_patterns:
        m_date = re.search(pat, text, flags=re.I)
        if m_date and _tradr_valid_value(m_date.group(1)):
            d = parse_any_date_to_yyyymmdd(m_date.group(1))
            row["meta_asof"] = yyyymmdd_to_iso(d) if d else clean_text(m_date.group(1))
            break

    # FilePoint 目前常見順序是「值在前、label 在後」。
    row["nav"] = _tradr_extract_value_before_label(text, "NAV", is_money=True)
    row["closing_price"] = _tradr_extract_value_before_label(text, "Closing Price", is_money=True)
    row["premium_discount_pct"] = _tradr_extract_value_before_label(text, "Premium/Discount", is_pct=True)
    row["median_bid_ask_spread_30d_pct"] = _tradr_extract_value_before_label(text, "30-Day Median Bid-Ask Spread", is_pct=True)
    row["aum_usd"] = _tradr_extract_value_before_label(text, "AUM", is_money=True)
    row["shares_outstanding"] = _tradr_extract_value_before_label(text, "Shares Outstanding", is_scaled=True)

    # 部分版型是 label 在前、value 在後。
    label_after_patterns = {
        "nav": (r"\bNAV\b\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*([KMB]?)", True),
        "closing_price": (r"Closing Price\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*([KMB]?)", True),
        "premium_discount_pct": (r"Premium/Discount\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*%", False),
        "median_bid_ask_spread_30d_pct": (r"30-Day Median Bid-Ask Spread\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*%", False),
        "aum_usd": (r"\bAUM\b\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*([KMB]?)", True),
        "shares_outstanding": (r"Shares Outstanding\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*([KMB]?)", True),
    }
    for key, (pat, scaled) in label_after_patterns.items():
        if pd.isna(row[key]):
            m = re.search(pat, text, flags=re.I)
            if m:
                row[key] = _tradr_scaled_value(m.group(1), m.group(2) if scaled and m.lastindex and m.lastindex >= 2 else "") if scaled else safe_float(m.group(1))

    if not pd.isna(row["nav"]) and not pd.isna(row["closing_price"]):
        row["premium_discount_usd"] = float(row["closing_price"]) - float(row["nav"])

    # 若官方只提供 NAV 與收盤價，Premium/Discount 依定義反推。
    if pd.isna(row["premium_discount_pct"]) and not pd.isna(row["nav"]) and not pd.isna(row["closing_price"]) and float(row["nav"]) != 0:
        row["premium_discount_pct"] = (float(row["closing_price"]) / float(row["nav"]) - 1) * 100
        row["note"] = "官方商品頁未直接解析到 Premium/Discount，使用 Closing Price / NAV - 1 反推。"

    required = ["nav", "closing_price", "premium_discount_pct", "aum_usd", "shares_outstanding"]
    numeric_count = sum(not pd.isna(row[k]) for k in required)
    row["parse_ok"] = bool(row["meta_asof"] and numeric_count >= 2)
    row["complete_ok"] = bool(row["meta_asof"] and all(not pd.isna(row[k]) for k in required))
    return row


def _tradr_product_page_iframe_urls(html, product_url, ticker):
    """只從 tradretfs.com/<ticker> 商品頁解析官方 NAV iframe URL。"""
    soup = BeautifulSoup(html or "", "html.parser")
    urls = []
    for iframe in soup.find_all("iframe"):
        for attr in ["src", "data-src", "data-lazy-src", "data-url"]:
            src = clean_text(iframe.get(attr, ""))
            if not src:
                continue
            full = requests.compat.urljoin(product_url, src)
            low = full.lower()
            if "filepoint" in low and re.search(r"/nav(?:\.html)?(?:[?#]|$)", low):
                urls.append(full)

    # 部分網站建構器把 iframe URL 放在 script / JSON 中。
    for m in re.finditer(r"https?://[^\"'<>\s]+filepoint[^\"'<>\s]+/nav(?:\.html)?[^\"'<>\s]*", html or "", flags=re.I):
        urls.append(m.group(0).replace("\\/", "/"))

    # 商品頁已成功讀取但 iframe 屬性被前端延後建立時，才使用同一官方 iframe 規則補候選。
    ticker_low = clean_text(ticker).lower()
    ticker_up = clean_text(ticker).upper()
    urls.extend([
        TRADR_NAV_URL_TEMPLATE.format(ticker=ticker_low),
        f"https://axsetf.filepoint.live/v2/{ticker_low}/nav.html",
        f"https://axsetf.filepoint.live/v2/{ticker_up}/nav.html",
    ])

    out = []
    seen = set()
    for url in urls:
        url = clean_text(url)
        if not url:
            continue
        # 加入無快取候選，避免 CDN 暫存 TBD；仍是同一個商品頁官方 iframe。
        for candidate in [url, url + ("&" if "?" in url else "?") + f"_={int(time.time())}"]:
            if candidate not in seen:
                seen.add(candidate)
                out.append(candidate)
    return out


def _tradr_row_score(row):
    required = ["nav", "closing_price", "premium_discount_pct", "aum_usd", "shares_outstanding"]
    score = sum(not pd.isna(row.get(k, pd.NA)) for k in required)
    if clean_text(row.get("meta_asof", "")):
        score += 2
    return score


def fetch_tradr_nav_meta(product_row):
    """
    第一階段：只由 tradretfs.com/<ticker> 商品頁進入，解析其官方 NAV iframe。
    若 iframe 尚未渲染而得到 TBD，fetch_all_tradr_meta() 會再用單一 Playwright Chromium 補抓。
    """
    ticker = clean_text(product_row.get("etf", "")).upper()
    product_url = clean_text(product_row.get("product_url", "")) or TRADR_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower())
    base = {
        "etf": ticker,
        "issuer": "TradR",
        "fund_name": clean_text(product_row.get("fund_name", "")),
        "reference_security": clean_text(product_row.get("reference_security", "")),
        "target": clean_text(product_row.get("target", "")),
        "exposure": clean_text(product_row.get("exposure", "")),
        "reset_period": clean_text(product_row.get("reset_period", "")),
        "inception_date": clean_text(product_row.get("inception_date", "")),
        "options_available": clean_text(product_row.get("options_available", "")),
        "product_url": product_url,
        "product_list_source": clean_text(product_row.get("product_list_source", "")),
    }
    best = None
    errors = []

    try:
        page = http_get(product_url, timeout=30, retries=3)
        iframe_urls = _tradr_product_page_iframe_urls(page.text, product_url, ticker)
        for iframe_url in iframe_urls:
            try:
                headers = {
                    "User-Agent": SESSION.headers.get("User-Agent", "Mozilla/5.0"),
                    "Accept-Language": "en-US,en;q=0.9",
                    "Referer": product_url,
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                }
                r = requests.get(iframe_url, headers=headers, timeout=20)
                r.raise_for_status()
                parsed = _tradr_parse_nav_html(r.text, product_url)
                parsed["source_url"] = product_url
                parsed["meta_source"] = "tradr_product_page_iframe_http"
                parsed["shares_outstanding_source"] = "tradr_product_page_iframe_http"
                if best is None or _tradr_row_score(parsed) > _tradr_row_score(best):
                    best = parsed
                if parsed.get("complete_ok"):
                    break
            except Exception as e:
                errors.append(f"{iframe_url}: {e}")
    except Exception as e:
        errors.append(f"{product_url}: {e}")

    if best is None:
        best = {
            "meta_asof": "", "nav": pd.NA, "closing_price": pd.NA,
            "premium_discount_usd": pd.NA, "premium_discount_pct": pd.NA,
            "median_bid_ask_spread_30d_pct": pd.NA,
            "aum_usd": pd.NA, "shares_outstanding": pd.NA,
            "meta_source": "tradr_product_page_http_error",
            "shares_outstanding_source": "tradr_product_page_http_error",
            "source_url": product_url,
            "note": "TradR 官方商品頁／商品頁 NAV iframe 暫時無法解析；未使用 Yahoo 備援。 " + "；".join(errors[-3:]),
            "parse_ok": False,
            "complete_ok": False,
        }

    best.pop("parse_ok", None)
    best.pop("complete_ok", None)
    if errors and not clean_text(best.get("note", "")):
        best["note"] = "商品頁部分 iframe 候選失敗；缺值將交由 Playwright 讀取商品頁內已渲染資料。"
    result = {**base, **best}
    result["fetched_at_taipei"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    return result


def _tradr_needs_browser(row):
    required = ["meta_asof", "nav", "closing_price", "premium_discount_pct", "aum_usd", "shares_outstanding"]
    for key in required:
        if key == "meta_asof":
            if not clean_text(row.get(key, "")):
                return True
        elif pd.isna(row.get(key, pd.NA)):
            return True
    return False


def _tradr_playwright_read_current_frame(page, product_url, ticker):
    """
    先開 TradR 商品頁，再尋找其 FilePoint 官方 NAV iframe。

    v3.8.28：不再以「頁面出現至少五個數字」判定完成，因為日期、NAV、
    Closing Price、Premium/Discount 已可能提早滿足該條件，而 AUM／Shares
    Outstanding 仍是 TBD。現在會反覆讀取 iframe，並直接使用
    _tradr_parse_nav_html(...)["complete_ok"] 判斷所有必要欄位均已完成渲染。
    """
    page.goto(
        product_url,
        wait_until="domcontentloaded",
        timeout=int(TRADR_PLAYWRIGHT_PAGE_LOAD_TIMEOUT_MS),
    )

    def is_nav_frame_url(url):
        low = clean_text(url).lower()
        return bool("filepoint" in low and re.search(r"/nav(?:\.html)?(?:[?#]|$)", low))

    deadline = time.time() + max(1.0, TRADR_PLAYWRIGHT_WAIT_TIMEOUT_MS / 1000.0)
    nav_frame = None
    while time.time() < deadline:
        for frame in page.frames:
            if is_nav_frame_url(frame.url):
                nav_frame = frame
                break
        if nav_frame is not None:
            break
        page.wait_for_timeout(250)

    # 找不到已建立的 frame 時，仍先從「已開啟的商品頁 HTML」解析官方 iframe URL，
    # 再於同一個 Playwright page 直接開啟該官方 iframe。
    if nav_frame is None:
        product_html = page.content() or ""
        iframe_urls = _tradr_product_page_iframe_urls(product_html, product_url, ticker)
        preferred = []
        ticker_up = clean_text(ticker).upper()
        ticker_low = clean_text(ticker).lower()
        for url in iframe_urls:
            clean_url = re.sub(r"([?&])_=\d+", "", clean_text(url))
            low = clean_url.lower()
            if f"/v2/{ticker_low}/" in low:
                preferred.insert(0, clean_url)
            else:
                preferred.append(clean_url)
        iframe_url = next((u for u in preferred if is_nav_frame_url(u)), "")
        if not iframe_url:
            raise RuntimeError("TradR 商品頁找不到 FilePoint 官方 NAV iframe。")
        page.goto(
            iframe_url,
            wait_until="domcontentloaded",
            timeout=int(TRADR_PLAYWRIGHT_PAGE_LOAD_TIMEOUT_MS),
        )
        nav_frame = page.main_frame

    try:
        nav_frame.wait_for_load_state(
            "domcontentloaded",
            timeout=int(TRADR_PLAYWRIGHT_PAGE_LOAD_TIMEOUT_MS),
        )
    except Exception:
        pass

    # 欄位級等待：以 Python 共用解析器判斷是否真的取得完整五個必要數值。
    field_deadline = time.time() + max(1.0, TRADR_PLAYWRIGHT_FIELD_WAIT_TIMEOUT_MS / 1000.0)
    best_html = ""
    best_text = ""
    best_score = -1

    while time.time() < field_deadline:
        try:
            body_text = clean_text(nav_frame.locator("body").inner_text(timeout=4_000))
        except Exception:
            body_text = ""
        try:
            html = nav_frame.content() or ""
        except Exception:
            html = ""

        parsed = _tradr_parse_nav_html(html, product_url, visible_text=body_text)
        score = _tradr_row_score(parsed)
        if score > best_score:
            best_score = score
            best_html = html
            best_text = body_text

        if parsed.get("complete_ok"):
            return nav_frame.url, html, body_text

        # AUM／Shares 通常由較晚完成的前端請求填入；短暫等待後重讀 DOM。
        page.wait_for_timeout(400)

    # 超時仍回傳本輪取得的最佳內容，由外層重試輪次只重抓仍缺欄位的 ETF。
    return nav_frame.url, best_html, best_text

def _tradr_playwright_fetch_meta(page, product_row):
    """以單一 Playwright page 開啟 TradR 商品頁並讀取其官方 NAV iframe。"""
    ticker = clean_text(product_row.get("etf", "")).upper()
    product_url = clean_text(product_row.get("product_url", "")) or TRADR_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower())

    iframe_url, html, body_text = _tradr_playwright_read_current_frame(page, product_url, ticker)
    parsed = _tradr_parse_nav_html(html, product_url, visible_text=body_text)
    parsed["source_url"] = product_url
    parsed["meta_source"] = "tradr_product_page_playwright_iframe"
    parsed["shares_outstanding_source"] = "tradr_product_page_playwright_iframe"
    iframe_note = f"TradR 商品頁 FilePoint 官方 NAV iframe：{iframe_url}" if iframe_url else "TradR 商品頁 FilePoint 官方 NAV iframe。"
    parsed["note"] = "；".join(x for x in [clean_text(parsed.get("note", "")), iframe_note] if x)
    return parsed


def _tradr_launch_playwright_browser(playwright):
    """
    v3.8.26：TradR 固定使用 Playwright bundled Chromium。

    Colab 的 /usr/bin/chromium-browser 常只是要求 Snap 的包裝器，不能直接啟動；
    此外 Playwright bundled Chromium 仍需要 libatk、libgbm、libnss 等系統函式庫。
    因此首次進入 TradR 瀏覽器補抓時，直接使用 Playwright 官方安裝命令：
        python -m playwright install --with-deps chromium
    它會同時安裝瀏覽器與目前 Linux 所需依賴，後續重跑通常只做快速檢查。
    """
    launch_args = [
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-dev-shm-usage",
        "--disable-blink-features=AutomationControlled",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    errors = []

    install_cmd = [sys.executable, "-m", "playwright", "install"]
    if TRADR_PLAYWRIGHT_INSTALL_WITH_DEPS:
        install_cmd.append("--with-deps")
    install_cmd.append("chromium")

    try:
        # 不使用 /usr/bin/chromium-browser，避免 Colab 的 Snap stub。
        subprocess.check_call(install_cmd)
    except Exception as e:
        errors.append(f"Playwright Chromium／系統依賴安裝失敗={e}")

    try:
        return playwright.chromium.launch(headless=True, args=launch_args)
    except Exception as e:
        errors.append(f"Playwright bundled Chromium 啟動失敗={e}")

    # 部分環境第一次 install --with-deps 後，動態連結器快取尚未刷新；
    # 更新一次 ldconfig 再重試，仍只使用 Playwright bundled Chromium。
    try:
        if os.name == "posix" and shutil.which("ldconfig"):
            subprocess.run(["ldconfig"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return playwright.chromium.launch(headless=True, args=launch_args)
    except Exception as e:
        errors.append(f"ldconfig 後重試仍失敗={e}")

    raise RuntimeError("；".join(errors) or "Playwright bundled Chromium 無法啟動。")

def _tradr_merge_rendered_result(old_row, rendered):
    out = dict(old_row)
    value_cols = [
        "meta_asof", "nav", "closing_price", "premium_discount_usd", "premium_discount_pct",
        "median_bid_ask_spread_30d_pct", "aum_usd", "shares_outstanding",
    ]
    for key in value_cols:
        val = rendered.get(key, pd.NA)
        if key == "meta_asof":
            if clean_text(val):
                out[key] = val
        elif not pd.isna(val):
            out[key] = val

    if _tradr_row_score(rendered) >= _tradr_row_score(old_row):
        for key in ["meta_source", "shares_outstanding_source", "source_url"]:
            out[key] = rendered.get(key, out.get(key, ""))
    old_note = clean_text(old_row.get("note", ""))
    new_note = clean_text(rendered.get("note", ""))
    out["note"] = "；".join(dict.fromkeys(x for x in [old_note, new_note] if x))
    out["fetched_at_taipei"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    return out



def _tradr_playwright_enrich_missing(rows, products, missing_tickers):
    """
    在獨立執行緒中啟動 Playwright Sync API。

    v3.8.28：第一輪只要 AUM／Shares 尚未完成渲染，就保留在 remaining；
    後續輪次只重抓 remaining ticker。共用同一 Browser／Context，並在每輪建立
    新 Page，保留瀏覽器快取與已載入的 FilePoint 前端資源，同時避免舊頁狀態干擾。
    """
    local_rows = [dict(r) for r in rows]
    errors = []
    browser = None
    context = None

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = _tradr_launch_playwright_browser(playwright)
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
                ),
                locale="en-US",
                viewport={"width": 1920, "height": 1080},
                java_script_enabled=True,
                ignore_https_errors=False,
            )

            by_ticker = {clean_text(r.get("etf", "")): i for i, r in enumerate(local_rows)}
            product_map = {clean_text(r.get("etf", "")): r for _, r in products.iterrows()}
            initial_tickers = list(dict.fromkeys(clean_text(x) for x in missing_tickers if clean_text(x)))
            initial_set = set(initial_tickers)
            remaining = initial_tickers[:]
            total = len(initial_tickers)

            for pass_no in range(1, max(1, int(TRADR_PLAYWRIGHT_MAX_PASSES)) + 1):
                if not remaining:
                    break

                if TRADR_PLAYWRIGHT_SHOW_PROGRESS and pass_no > 1:
                    print(
                        f"TradR 商品頁 Playwright 第 {pass_no} 輪重試："
                        f"待補 {len(remaining)} 檔"
                    )

                page = context.new_page()
                page.set_default_timeout(int(TRADR_PLAYWRIGHT_WAIT_TIMEOUT_MS))
                page.set_default_navigation_timeout(int(TRADR_PLAYWRIGHT_PAGE_LOAD_TIMEOUT_MS))

                current_round = remaining[:]
                round_total = len(current_round)
                try:
                    for n, ticker in enumerate(current_round, start=1):
                        try:
                            rendered = _tradr_playwright_fetch_meta(
                                page,
                                product_map.get(ticker, {"etf": ticker}),
                            )
                            idx = by_ticker[ticker]
                            local_rows[idx] = _tradr_merge_rendered_result(local_rows[idx], rendered)
                        except Exception as e:
                            idx = by_ticker[ticker]
                            old_note = clean_text(local_rows[idx].get("note", ""))
                            err_note = f"TradR 商品頁 Playwright 第 {pass_no} 輪失敗：{e}"
                            local_rows[idx]["note"] = "；".join(
                                dict.fromkeys(x for x in [old_note, err_note] if x)
                            )

                        # 依目前完整資料重新計算，不使用容易重複累加的局部計數器。
                        completed_count = sum(
                            1 for t in initial_tickers
                            if t in by_ticker and not _tradr_needs_browser(local_rows[by_ticker[t]])
                        )
                        if TRADR_PLAYWRIGHT_SHOW_PROGRESS and (
                            n == 1 or n % 5 == 0 or n == round_total
                        ):
                            prefix = "TradR 商品頁 Playwright" if pass_no == 1 else f"TradR 商品頁 Playwright 第 {pass_no} 輪"
                            print(f"{prefix}：{n}/{round_total}，累計成功 {completed_count}/{total}")

                        time.sleep(max(0, float(TRADR_PLAYWRIGHT_REQUEST_DELAY)))
                finally:
                    try:
                        page.close()
                    except Exception:
                        pass

                remaining = [
                    t for t in initial_tickers
                    if t in by_ticker and _tradr_needs_browser(local_rows[by_ticker[t]])
                ]
                if remaining and pass_no < max(1, int(TRADR_PLAYWRIGHT_MAX_PASSES)):
                    time.sleep(max(0, float(TRADR_PLAYWRIGHT_RETRY_DELAY)))

            remaining_tickers = [
                clean_text(r.get("etf", ""))
                for r in local_rows
                if clean_text(r.get("etf", "")) in initial_set and _tradr_needs_browser(r)
            ]
            if TRADR_PLAYWRIGHT_SHOW_PROGRESS:
                if remaining_tickers:
                    print(
                        f"TradR 商品頁 Playwright 最終：成功 {total - len(remaining_tickers)}/{total}；"
                        f"仍缺欄位：{', '.join(sorted(remaining_tickers))}"
                    )
                else:
                    print(f"TradR 商品頁 Playwright 最終：成功 {total}/{total}；全部欄位完整。")
    except Exception as e:
        errors.append(f"TradR 商品頁 Playwright 無法啟動：{e}")
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass

    return local_rows, errors

def fetch_all_tradr_meta():
    products, list_errors = fetch_tradr_product_list()
    rows = []

    # 第一階段：每檔先從 tradretfs.com/<ticker> 商品頁解析官方 NAV iframe。
    with ThreadPoolExecutor(max_workers=max(1, int(TRADR_MAX_WORKERS))) as executor:
        futures = {executor.submit(fetch_tradr_nav_meta, row): clean_text(row.get("etf", "")) for _, row in products.iterrows()}
        for future in as_completed(futures):
            ticker = futures[future]
            try:
                rows.append(future.result())
            except Exception as e:
                product_match = products.loc[products["etf"] == ticker]
                product_url = TRADR_PRODUCT_URL_TEMPLATE.format(ticker=ticker.lower())
                rows.append({
                    "etf": ticker,
                    "issuer": "TradR",
                    "fund_name": clean_text(product_match["fund_name"].iloc[0]) if not product_match.empty else "",
                    "product_url": product_url,
                    "meta_asof": "",
                    "nav": pd.NA,
                    "closing_price": pd.NA,
                    "premium_discount_usd": pd.NA,
                    "premium_discount_pct": pd.NA,
                    "median_bid_ask_spread_30d_pct": pd.NA,
                    "aum_usd": pd.NA,
                    "shares_outstanding": pd.NA,
                    "meta_source": "tradr_worker_error",
                    "shares_outstanding_source": "tradr_worker_error",
                    "source_url": product_url,
                    "note": str(e),
                    "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                })

    # 第二階段：只補 HTTP 仍缺任一指定欄位的 ETF；所有商品共用單一 Playwright Chromium。
    missing_tickers = [clean_text(r.get("etf", "")) for r in rows if _tradr_needs_browser(r)]
    if TRADR_USE_PRODUCT_PAGE_PLAYWRIGHT and missing_tickers:
        try:
            # Playwright Sync API 放在專用執行緒，避免 Colab/Jupyter 主執行緒的 asyncio loop 衝突。
            with ThreadPoolExecutor(max_workers=1) as browser_executor:
                future = browser_executor.submit(
                    _tradr_playwright_enrich_missing,
                    rows,
                    products,
                    missing_tickers,
                )
                rows, playwright_errors = future.result()
            list_errors.extend(playwright_errors)
        except Exception as e:
            list_errors.append(f"TradR 商品頁 Playwright 執行失敗：{e}")

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("etf").reset_index(drop=True)
    return df, list_errors


def fetch_tradr_snapshot(snapshot_date):
    """抓取 TradR 官方資料並回傳 DataFrame；v3.8.31 僅供合併快照使用。"""
    snapshot_date = normalize_date_input(snapshot_date)
    df, errors = fetch_all_tradr_meta()
    if df.empty:
        raise RuntimeError("TradR ETF 清單與資料全部抓取失敗。")
    df.insert(1, "snapshot_date", snapshot_date)
    missing_count = int(df["shares_outstanding"].isna().sum()) if "shares_outstanding" in df.columns else len(df)
    if missing_count:
        errors.append(f"TradR 共 {len(df)} 檔，其中 {missing_count} 檔未取得 Shares Outstanding；請查看 note/meta_source。")
    return df, errors


def compare_tradr_meta(today_df, compare_df):
    t = today_df.copy()
    c = compare_df.copy()
    numeric_cols = [
        "nav", "closing_price", "premium_discount_usd", "premium_discount_pct",
        "median_bid_ask_spread_30d_pct", "aum_usd", "shares_outstanding",
        "holdings_csv_shares_outstanding",
    ]
    text_cols = [
        "etf", "issuer", "snapshot_date", "meta_asof", "fund_name", "reference_security", "target",
        "exposure", "reset_period", "inception_date", "options_available", "product_url",
        "product_list_source", "meta_source", "nav_source", "market_price_source", "aum_source",
        "premium_discount_source", "shares_outstanding_source", "shares_date_check",
        "holdings_csv_asof", "holdings_csv_asof_source", "holdings_csv_trade_date_raw",
        "expected_meta_asof", "product_page_asof_raw", "official_page_date_check",
        "holdings_csv_url", "source_url", "note",
    ]
    for df in [t, c]:
        for col in numeric_cols:
            if col not in df.columns:
                df[col] = pd.NA
            df[col] = _numeric_series(df[col])
        for col in text_cols:
            if col not in df.columns:
                df[col] = ""

    keep = text_cols + numeric_cols
    t = t[keep].add_suffix("_today").rename(columns={"etf_today": "etf"})
    c = c[keep].add_suffix("_compare").rename(columns={"etf_compare": "etf"})
    m = c.merge(t, on="etf", how="outer")

    for col in ["shares_outstanding", "nav", "aum_usd", "closing_price"]:
        m[f"delta_{col}"] = m[f"{col}_today"] - m[f"{col}_compare"]
        m[f"delta_{col}_pct"] = m.apply(
            lambda r: (r[f"delta_{col}"] / r[f"{col}_compare"] * 100)
            if not pd.isna(r[f"{col}_compare"]) and float(r[f"{col}_compare"]) != 0 else pd.NA,
            axis=1,
        )

    # 報告格式參照「ETF股數變化」，並依需求只放最新日期的 Premium/Discount。
    issuer_display = m["issuer_today"].fillna("").apply(clean_text)
    issuer_display = issuer_display.where(
        issuer_display != "",
        m["issuer_compare"].fillna("").apply(clean_text),
    )
    out = pd.DataFrame({
        "etf": m["etf"],
        "issuer_today": issuer_display,
        "snapshot_date_compare": m["snapshot_date_compare"],
        "snapshot_date_today": m["snapshot_date_today"],
        "meta_asof_compare": m["meta_asof_compare"],
        "meta_asof_today": m["meta_asof_today"],
        "fund_name_today": m["fund_name_today"],
        "shares_outstanding_compare": m["shares_outstanding_compare"],
        "shares_outstanding_today": m["shares_outstanding_today"],
        "delta_shares_outstanding": m["delta_shares_outstanding"],
        "delta_shares_outstanding_pct": m["delta_shares_outstanding_pct"],
        "reference_security_today": m["reference_security_today"],
        "target_today": m["target_today"],
        "exposure_today": m["exposure_today"],
        "reset_period_today": m["reset_period_today"],
        "inception_date_today": m["inception_date_today"],
        "options_available_today": m["options_available_today"],
        "nav_compare": m["nav_compare"],
        "nav_today": m["nav_today"],
        "delta_nav": m["delta_nav"],
        "delta_nav_pct": m["delta_nav_pct"],
        "closing_price_compare": m["closing_price_compare"],
        "closing_price_today": m["closing_price_today"],
        "delta_closing_price": m["delta_closing_price"],
        "delta_closing_price_pct": m["delta_closing_price_pct"],
        "aum_usd_compare": m["aum_usd_compare"],
        "aum_usd_today": m["aum_usd_today"],
        "delta_aum_usd": m["delta_aum_usd"],
        "delta_aum_usd_pct": m["delta_aum_usd_pct"],
        "Premium/Discount": m["premium_discount_pct_today"],
        "Premium/Discount_USD": m["premium_discount_usd_today"],
        "median_bid_ask_spread_30d_pct_today": m["median_bid_ask_spread_30d_pct_today"],
        "holdings_csv_shares_outstanding_compare": m["holdings_csv_shares_outstanding_compare"],
        "holdings_csv_shares_outstanding_today": m["holdings_csv_shares_outstanding_today"],
        "holdings_csv_asof_compare": m["holdings_csv_asof_compare"],
        "holdings_csv_asof_today": m["holdings_csv_asof_today"],
        "holdings_csv_asof_source_compare": m["holdings_csv_asof_source_compare"],
        "holdings_csv_asof_source_today": m["holdings_csv_asof_source_today"],
        "shares_date_check_compare": m["shares_date_check_compare"],
        "shares_date_check_today": m["shares_date_check_today"],
        "shares_outstanding_source_compare": m["shares_outstanding_source_compare"],
        "shares_outstanding_source_today": m["shares_outstanding_source_today"],
        "nav_source_compare": m["nav_source_compare"],
        "nav_source_today": m["nav_source_today"],
        "market_price_source_compare": m["market_price_source_compare"],
        "market_price_source_today": m["market_price_source_today"],
        "aum_source_compare": m["aum_source_compare"],
        "aum_source_today": m["aum_source_today"],
        "premium_discount_source_today": m["premium_discount_source_today"],
        "product_list_source_today": m["product_list_source_today"],
        "product_url_today": m["product_url_today"],
        "meta_source_today": m["meta_source_today"],
        "source_url_today": m["source_url_today"],
        "expected_meta_asof_compare": m["expected_meta_asof_compare"],
        "expected_meta_asof_today": m["expected_meta_asof_today"],
        "product_page_asof_raw_compare": m["product_page_asof_raw_compare"],
        "product_page_asof_raw_today": m["product_page_asof_raw_today"],
        "official_page_date_check_compare": m["official_page_date_check_compare"],
        "official_page_date_check_today": m["official_page_date_check_today"],
        "holdings_csv_url_today": m["holdings_csv_url_today"],
        "note_compare": m["note_compare"],
        "note_today": m["note_today"],
    })
    return out.sort_values("etf").reset_index(drop=True)


# ============================================================
# 4F. v3.8.38 最小修正：Direxion 沿用 v3.8.31 官方產品頁日期定位 + 官方 Holdings CSV 股數
# ============================================================


def _direxion_target_number(x):
    s = clean_text(x).replace("−", "-").replace("–", "-").replace("—", "-")
    m = re.search(r"([-+]?\d+(?:\.\d+)?)\s*%", s)
    if not m:
        return pd.NA
    try:
        return float(m.group(1))
    except Exception:
        return pd.NA


def _direxion_product_url_map(soup):
    """從 all-etfs 頁面的 ticker 連結建立 ticker -> product URL。"""
    out = {}
    for a in soup.find_all("a", href=True):
        ticker = clean_text(a.get_text(" ")).upper()
        href = clean_text(a.get("href", ""))
        if not re.fullmatch(r"[A-Z][A-Z0-9]{1,5}", ticker):
            continue
        if "/product/" not in href:
            continue
        out.setdefault(ticker, requests.compat.urljoin(DIREXION_PRODUCT_LIST_FETCH_URL, href))
    return out


def _standardize_direxion_product_table(df, product_urls=None):
    df = df.copy()
    df.columns = _flatten_html_columns(df.columns)
    mapping = {}
    for c in df.columns:
        low = clean_text(c).lower()
        norm = re.sub(r"[^a-z0-9]+", "", low)
        if norm == "ticker" or norm.endswith("ticker"):
            mapping[c] = "etf"
        elif norm in ["name", "fundname"] or "fundname" in norm:
            mapping[c] = "fund_name"
        elif "index" in norm or "benchmark" in norm or "referencesecurity" in norm:
            mapping[c] = "reference_security"
        elif norm in ["dailytarget", "target", "targetleverage", "leverage"] or "dailytarget" in norm:
            mapping[c] = "target"
    df = df.rename(columns=mapping)

    expected = ["etf", "fund_name", "reference_security", "target"]
    for c in expected:
        if c not in df.columns:
            df[c] = ""
    df = df[expected].copy()
    for c in expected:
        df[c] = df[c].apply(clean_text)

    df["etf"] = df["etf"].str.upper().str.extract(r"([A-Z][A-Z0-9]{1,5})", expand=False).fillna("")
    df["target_number"] = df["target"].apply(_direxion_target_number)
    df = df[
        df["etf"].str.match(r"^[A-Z][A-Z0-9]{1,5}$", na=False)
        & df["target_number"].notna()
        & (df["target_number"].abs() >= 100)
    ].copy()

    df["target"] = df["target_number"].apply(
        lambda x: f"{float(x):+g}%" if not pd.isna(x) else ""
    )
    df["exposure"] = df["target_number"].apply(
        lambda x: "Long" if not pd.isna(x) and float(x) > 0 else ("Short" if not pd.isna(x) and float(x) < 0 else "")
    )
    df["reset_period"] = "Daily"
    df["inception_date"] = ""
    df["options_available"] = ""
    product_urls = product_urls or {}
    df["product_url"] = df["etf"].map(product_urls).fillna("")
    df["source_url"] = df["product_url"].where(df["product_url"] != "", DIREXION_PRODUCT_LIST_URL)
    df = df.drop(columns=["target_number"])
    df = df.drop_duplicates("etf", keep="first").sort_values("etf").reset_index(drop=True)
    return df


def _direxion_rows_from_html(soup):
    """pd.read_html 失敗時，直接由 tr/td 解析官方產品列。"""
    product_urls = _direxion_product_url_map(soup)
    rows = []
    for tr in soup.find_all("tr"):
        cells = [clean_text(x.get_text(" ")) for x in tr.find_all(["th", "td"])]
        if len(cells) < 3:
            continue

        ticker = ""
        for a in tr.find_all("a", href=True):
            candidate = clean_text(a.get_text(" ")).upper()
            if re.fullmatch(r"[A-Z][A-Z0-9]{1,5}", candidate):
                ticker = candidate
                break
        if not ticker:
            for cell in cells:
                candidate = clean_text(cell).upper()
                if re.fullmatch(r"[A-Z][A-Z0-9]{1,5}", candidate):
                    ticker = candidate
                    break
        if not ticker:
            continue

        target = next((cell for cell in cells if not pd.isna(_direxion_target_number(cell))), "")
        target_num = _direxion_target_number(target)
        if pd.isna(target_num) or abs(float(target_num)) < 100:
            continue

        fund_name = next((cell for cell in cells if "direxion" in cell.lower() and "etf" in cell.lower()), "")
        ignored = {ticker, fund_name, target, "Downloads", "Expand", "+ Expand"}
        reference_security = ""
        for cell in cells:
            if cell in ignored or not cell:
                continue
            if "prospectus" in cell.lower() or "factsheet" in cell.lower():
                continue
            reference_security = cell
            break

        rows.append({
            "etf": ticker,
            "fund_name": fund_name,
            "reference_security": reference_security,
            "target": target,
        })

    if not rows:
        return pd.DataFrame()
    return _standardize_direxion_product_table(pd.DataFrame(rows), product_urls=product_urls)


def _direxion_request_headers(referer="https://www.direxion.com/"):
    """Direxion 專用瀏覽器標頭；部分邊緣節點會拒絕一般 requests 標頭。"""
    return {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/pdf,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": referer,
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
        "Upgrade-Insecure-Requests": "1",
    }


def _direxion_http_get(url, timeout=45, retries=2, referer="https://www.direxion.com/"):
    last_err = None
    for i in range(retries):
        try:
            r = SESSION.get(
                url,
                headers=_direxion_request_headers(referer=referer),
                timeout=timeout,
                allow_redirects=True,
            )
            r.raise_for_status()
            if not r.encoding or r.encoding.lower() in ["iso-8859-1", "ascii"]:
                r.encoding = r.apparent_encoding
            return r
        except Exception as e:
            last_err = e
            time.sleep(0.8 + i * 0.8)
    raise RuntimeError(f"Direxion HTTP 讀取失敗：{url}，err={last_err}")


def _direxion_reader_url(url):
    """將官方 URL 交給 Jina Reader；只作為官方網站被 403 阻擋時的文字轉讀備援。"""
    url = clean_text(url)
    if not url:
        return ""
    if url.startswith("https://"):
        return DIREXION_JINA_READER_PREFIX + url[len("https://"):]
    if url.startswith("http://"):
        return DIREXION_JINA_READER_PREFIX + url[len("http://"):]
    return DIREXION_JINA_READER_PREFIX + url




def _direxion_find_chrome_binary():
    """尋找 Colab／Linux 常見 Chromium 或 Chrome 執行檔。"""
    candidates = [
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return ""


def _direxion_find_chromedriver():
    candidates = [
        shutil.which("chromedriver"),
        "/usr/bin/chromedriver",
        "/usr/lib/chromium-browser/chromedriver",
        "/usr/lib/chromium/chromedriver",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return ""


def _direxion_ensure_chromium():
    """
    確保 Colab 有 Chrome/Chromium 瀏覽器。

    v3.8.20 不再要求系統同時存在 chromedriver，避免 Colab 的
    /usr/bin/chromedriver 與 Chromium 版本不合而在啟動時直接退出。
    """
    if _direxion_find_chrome_binary():
        return
    if not os.path.exists("/content"):
        raise RuntimeError("找不到 Chrome/Chromium；非 Colab 環境請先安裝瀏覽器。")

    subprocess.check_call(["apt-get", "update", "-qq"])
    last_error = None
    for cmd in [
        ["apt-get", "install", "-y", "-qq", "chromium"],
        ["apt-get", "install", "-y", "-qq", "chromium-browser"],
    ]:
        try:
            subprocess.check_call(cmd)
            if _direxion_find_chrome_binary():
                return
        except Exception as e:
            last_error = e

    raise RuntimeError(f"Chromium 自動安裝失敗：{last_error}")


def _direxion_create_webdriver():
    """
    建立單一 headless Chromium，只讀取 direxion.com 官方產品頁。

    v3.8.20 不直接使用 /usr/bin/chromedriver：
    1) 優先由 webdriver-manager 下載與目前 Chromium 相容的 driver。
    2) 下載路徑失敗時，才交由 Selenium Manager 自動處理。
    """
    _direxion_ensure_chromium()

    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-background-networking")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--remote-debugging-port=0")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=en-US")
    options.add_argument(
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.page_load_strategy = "eager"

    chrome_binary = _direxion_find_chrome_binary()
    if chrome_binary:
        options.binary_location = chrome_binary

    errors = []
    driver = None

    # 第一優先：明確使用 webdriver-manager 下載的 driver，完全避開
    # Colab 中可能損壞或版本不合的 /usr/bin/chromedriver。
    try:
        from webdriver_manager.chrome import ChromeDriverManager
        from webdriver_manager.core.os_manager import ChromeType
        driver_path = ChromeDriverManager(chrome_type=ChromeType.CHROMIUM).install()
        try:
            os.chmod(driver_path, 0o755)
        except Exception:
            pass
        driver = webdriver.Chrome(service=Service(driver_path), options=options)
    except Exception as e:
        errors.append(f"webdriver-manager={e}")

    # 第二優先：Selenium Manager。先暫時把舊系統 driver 改名，避免被誤用。
    if driver is None:
        system_driver = _direxion_find_chromedriver()
        disabled_driver = ""
        try:
            if system_driver and os.path.isfile(system_driver):
                candidate = system_driver + ".direxion_disabled"
                try:
                    os.replace(system_driver, candidate)
                    disabled_driver = candidate
                except Exception:
                    disabled_driver = ""
            driver = webdriver.Chrome(options=options)
        except Exception as e:
            errors.append(f"Selenium Manager={e}")
        finally:
            if disabled_driver and os.path.exists(disabled_driver):
                try:
                    os.replace(disabled_driver, system_driver)
                except Exception:
                    pass

    if driver is None:
        raise RuntimeError("；".join(errors))

    driver.set_page_load_timeout(int(DIREXION_BROWSER_PAGE_LOAD_TIMEOUT))
    try:
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"},
        )
    except Exception:
        pass
    return driver

def _direxion_browser_get_html(driver, url):
    """用 Chromium 載入單一 Direxion 官方產品頁並等待 NAV 資料出現。"""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    driver.get(url)

    def ready(d):
        try:
            state = d.execute_script("return document.readyState")
            body = clean_text(d.find_element(By.TAG_NAME, "body").text)
        except Exception:
            return False
        low = body.lower()
        if any(x in low for x in ["403 forbidden", "access denied", "request blocked"]):
            return False
        has_nav = "nav (net asset value)" in low or "daily nav" in low or "net asset value (nav)" in low
        has_market = "daily market price" in low or "market price closing" in low
        return state in ["interactive", "complete"] and has_nav and has_market

    WebDriverWait(driver, int(DIREXION_BROWSER_WAIT_TIMEOUT)).until(ready)
    final_url = clean_text(driver.current_url) or url
    if "direxion.com/product/" not in final_url.lower():
        raise RuntimeError(f"瀏覽器被導向非 Direxion 產品頁：{final_url}")

    html = driver.page_source or ""
    body_text = clean_text(driver.find_element(By.TAG_NAME, "body").text)
    if not html or len(body_text) < 300:
        raise RuntimeError("Direxion 官方產品頁載入後內容不足。")
    return html, final_url


def _direxion_fetch_pages_with_curl_cffi(urls):
    """
    使用 curl_cffi 模擬真實 Chrome TLS／HTTP 指紋，直接讀取 Direxion 官方產品頁。
    請求目的地仍是 DIREXION_SELECTED_PRODUCT_URLS 中的 direxion.com 官方網址。
    """
    urls = [clean_text(x) for x in urls if clean_text(x)]
    urls = list(dict.fromkeys(urls))
    cache = {}
    errors = []
    if not urls:
        return cache, errors

    try:
        from curl_cffi import requests as curl_requests
    except Exception as e:
        return cache, [f"Direxion curl_cffi 匯入失敗：{e}"]

    session = curl_requests.Session()
    headers = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
        "Referer": "https://www.direxion.com/",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Upgrade-Insecure-Requests": "1",
    }

    total = len(urls)
    for idx, url in enumerate(urls, start=1):
        last_error = None
        for attempt in range(1, max(1, int(DIREXION_CURL_MAX_RETRIES)) + 1):
            try:
                r = session.get(
                    url,
                    headers=headers,
                    impersonate=DIREXION_CURL_IMPERSONATE,
                    timeout=float(DIREXION_CURL_TIMEOUT),
                    allow_redirects=True,
                )
                status = int(getattr(r, "status_code", 0) or 0)
                final_url = clean_text(str(getattr(r, "url", ""))) or url
                html = getattr(r, "text", "") or ""
                low = html.lower()

                if status >= 400:
                    raise RuntimeError(f"HTTP {status}")
                if "direxion.com/product/" not in final_url.lower():
                    raise RuntimeError(f"被導向非 Direxion 產品頁：{final_url}")
                if len(html) < 1500:
                    raise RuntimeError(f"HTML 過短：{len(html)} bytes")
                if any(x in low for x in [
                    "403 forbidden", "access denied", "request blocked",
                    "enable javascript and cookies to continue", "just a moment...",
                ]):
                    raise RuntimeError("取得 WAF／驗證頁而非產品頁")

                cache[url] = (html, final_url)
                last_error = None
                break
            except Exception as e:
                last_error = e
                if attempt < int(DIREXION_CURL_MAX_RETRIES):
                    time.sleep(0.8 * attempt)

        if last_error is not None:
            errors.append(f"Direxion curl_cffi 失敗 {url}: {last_error}")

        if DIREXION_CURL_SHOW_PROGRESS and (idx == 1 or idx % 5 == 0 or idx == total):
            print(f"Direxion 官方產品頁 curl_cffi：{idx}/{total}，成功 {len(cache)}")
        if DIREXION_CURL_REQUEST_DELAY:
            time.sleep(float(DIREXION_CURL_REQUEST_DELAY))

    try:
        session.close()
    except Exception:
        pass
    return cache, errors


def _direxion_fetch_pages_with_browser(urls):
    """以同一個 Chromium 工作階段依序讀取固定 Direxion 官方產品頁。"""
    urls = [clean_text(x) for x in urls if clean_text(x)]
    urls = list(dict.fromkeys(urls))
    cache = {}
    errors = []
    if not urls:
        return cache, errors

    driver = None
    try:
        driver = _direxion_create_webdriver()
        total = len(urls)
        for idx, url in enumerate(urls, start=1):
            last_error = None
            for attempt in range(1, max(1, int(DIREXION_BROWSER_MAX_RETRIES)) + 1):
                try:
                    html, final_url = _direxion_browser_get_html(driver, url)
                    cache[url] = (html, final_url)
                    last_error = None
                    break
                except Exception as e:
                    last_error = e
                    if attempt < int(DIREXION_BROWSER_MAX_RETRIES):
                        time.sleep(1.0)
            if last_error is not None:
                errors.append(f"Direxion Chromium 失敗 {url}: {last_error}")

            if DIREXION_BROWSER_SHOW_PROGRESS and (idx == 1 or idx % 5 == 0 or idx == total):
                print(f"Direxion 官方產品頁 Chromium：{idx}/{total}，成功 {len(cache)}")
            if DIREXION_BROWSER_REQUEST_DELAY:
                time.sleep(float(DIREXION_BROWSER_REQUEST_DELAY))
    except Exception as e:
        errors.append(f"Direxion Chromium 初始化／執行失敗：{e}")
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass

    return cache, errors


def _direxion_product_urls_from_markdown(text):
    out = {}
    patterns = [
        r"\[([A-Z][A-Z0-9]{1,5})\]\((https?://(?:www\.)?direxion\.com/product/[^)\s]+)\)",
        r"\b([A-Z][A-Z0-9]{1,5})\b[^\n]{0,120}(https?://(?:www\.)?direxion\.com/product/[^\s)]+)",
    ]
    for p in patterns:
        for m in re.finditer(p, text or "", flags=re.I):
            ticker = clean_text(m.group(1)).upper()
            url = clean_text(m.group(2)).rstrip(".,;")
            if ticker and url:
                out.setdefault(ticker, url)
    return out


def _direxion_rows_from_markdown(text, source_url):
    """解析 Jina Reader 產生的 Markdown table。"""
    rows = []
    product_urls = _direxion_product_urls_from_markdown(text)

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if "|" not in line:
            continue
        cells = [clean_text(x) for x in line.strip("|").split("|")]
        if len(cells) < 4:
            continue

        ticker = ""
        ticker_idx = None
        for idx, cell in enumerate(cells[:3]):
            m = re.search(r"(?:\[)?\b([A-Z][A-Z0-9]{1,5})\b", cell)
            if m:
                candidate = m.group(1).upper()
                # 排除 Markdown 表頭。
                if candidate not in {"ETF", "NAV"}:
                    ticker = candidate
                    ticker_idx = idx
                    break
        if not ticker:
            continue

        target = ""
        target_idx = None
        for idx, cell in enumerate(cells):
            if not pd.isna(_direxion_target_number(cell)):
                target = cell
                target_idx = idx
                break
        target_num = _direxion_target_number(target)
        if pd.isna(target_num) or abs(float(target_num)) < 100:
            continue

        fund_name = ""
        name_idx = None
        for idx, cell in enumerate(cells):
            # Markdown ticker cell 的 URL 本身含 direxion / etfs，不能誤當成 fund name。
            visible = clean_text(re.sub(r"\[([^\]]*)\]\([^)]+\)", r"\1", cell))
            if idx == ticker_idx and visible.upper() == ticker:
                continue
            if "direxion" in visible.lower() and "etf" in visible.lower():
                fund_name = visible
                name_idx = idx
                break
        if not fund_name:
            for idx, cell in enumerate(cells):
                visible = clean_text(re.sub(r"\[([^\]]*)\]\([^)]+\)", r"\1", cell))
                if idx == ticker_idx and visible.upper() == ticker:
                    continue
                if "daily" in visible.lower() and "etf" in visible.lower():
                    fund_name = visible
                    name_idx = idx
                    break

        reference_security = ""
        if name_idx is not None and target_idx is not None and name_idx + 1 < target_idx:
            reference_security = clean_text(cells[name_idx + 1])
        elif ticker_idx is not None and ticker_idx + 2 < len(cells):
            reference_security = clean_text(cells[ticker_idx + 2])

        link_match = re.search(
            r"\bhttps?://(?:www\.)?direxion\.com/product/[^\s)]+",
            line,
            flags=re.I,
        )
        product_url = clean_text(link_match.group(0)).rstrip(".,;") if link_match else product_urls.get(ticker, "")

        rows.append({
            "etf": ticker,
            "fund_name": fund_name,
            "reference_security": reference_security,
            "target": target,
            "product_url": product_url,
        })

    if not rows:
        return pd.DataFrame()

    df = _standardize_direxion_product_table(pd.DataFrame(rows), product_urls=product_urls)
    if "product_url" in df.columns:
        # _standardize 會依 product_urls 覆寫；逐列連結仍保留作補充。
        row_urls = pd.DataFrame(rows).drop_duplicates("etf").set_index("etf")["product_url"].to_dict()
        df["product_url"] = df.apply(
            lambda r: clean_text(r["product_url"]) or clean_text(row_urls.get(r["etf"], "")),
            axis=1,
        )
        df["source_url"] = df["product_url"].where(df["product_url"] != "", source_url)
    return df


def _direxion_rows_from_official_pdf(content, source_url):
    """
    解析 Direxion 官方 All ETFs Guide PDF。
    PDF 每一產品列格式穩定為：Ticker + Fund Name + Daily Target。
    """
    reader = PdfReader(io.BytesIO(content))
    rows = []
    last_reference = ""

    ignore_phrases = [
        "all etfs guide", "leveraged & inverse", "ticker fund name", "index (bloomberg",
        "daily bull", "daily bear", "single stock", "market-cap weighted", "international equity",
        "fixed income", "sector equity", "commodities", "crypto", "titans", "actively managed",
        "non-leveraged", "for information", "distributor", "an investor should", "there is no guarantee",
        "direxion shares", "unlike traditional", "use of leverage", "the return of", "investments.",
    ]

    for page in reader.pages:
        page_text = page.extract_text() or ""
        for raw_line in page_text.splitlines():
            line = clean_text(raw_line.replace("®", "").replace("ETF s", "ETFs"))
            if not line:
                continue

            m = re.match(
                r"^([A-Z][A-Z0-9]{1,5})\s+(.+?\bETF)\s+([-+]?\d+(?:\.\d+)?)%\s*$",
                line,
            )
            if m:
                ticker, fund_name, target_num = m.groups()
                rows.append({
                    "etf": ticker,
                    "fund_name": fund_name if fund_name.lower().startswith("direxion") else f"Direxion {fund_name}",
                    "reference_security": last_reference,
                    "target": f"{float(target_num):+g}%",
                    "product_url": "",
                })
                continue

            low = line.lower()
            if any(p in low for p in ignore_phrases):
                continue
            if line.startswith("*") or re.match(r"^\d+\s", line):
                continue
            if len(line) > 220:
                continue
            # 指數／單一股票名稱通常就在產品列前一行。
            last_reference = line

    if not rows:
        return pd.DataFrame()

    df = _standardize_direxion_product_table(pd.DataFrame(rows), product_urls={})
    df["source_url"] = source_url
    return df


def _direxion_parse_official_html(html, source_url):
    soup = BeautifulSoup(html, "html.parser")
    product_urls = _direxion_product_url_map(soup)
    frames = []

    try:
        tables = pd.read_html(io.StringIO(html))
    except Exception:
        tables = []

    for table in tables:
        cols = " ".join(_flatten_html_columns(table.columns)).lower()
        if "ticker" not in cols or "target" not in cols:
            continue
        std = _standardize_direxion_product_table(table, product_urls=product_urls)
        if not std.empty:
            frames.append(std)

    if frames:
        out = pd.concat(frames, ignore_index=True)
        out = out.drop_duplicates("etf", keep="first").sort_values("etf").reset_index(drop=True)
        if len(out) >= 10:
            out["source_url"] = out["product_url"].where(out["product_url"] != "", source_url)
            return out

    out = _direxion_rows_from_html(soup)
    if not out.empty:
        out["source_url"] = out["product_url"].where(out["product_url"] != "", source_url)
    return out


def fetch_direxion_product_list():
    errors = []

    # 1) 直接讀官方 HTML。query 版本在部分 Cloudflare 節點比 /all-etfs/ 穩定。
    for url in DIREXION_PRODUCT_LIST_FETCH_URLS:
        try:
            r = _direxion_http_get(url, timeout=45, retries=2)
            out = _direxion_parse_official_html(r.text, r.url)
            if len(out) >= 10:
                out["product_list_source"] = "direxion_official_html_daily_target_filter"
                return out, errors
            errors.append(f"Direxion HTML 未解析到足夠產品：{url}，rows={len(out)}")
        except Exception as e:
            errors.append(f"Direxion HTML 讀取失敗 {url}: {e}")

    # 2) Jina Reader 只轉讀官方頁面文字，避免 Colab IP 遭 403。
    if DIREXION_USE_JINA_READER_FALLBACK:
        for official_url in DIREXION_PRODUCT_LIST_FETCH_URLS[:2]:
            reader_url = _direxion_reader_url(official_url)
            try:
                r = http_get(reader_url, timeout=60, retries=2)
                out = _direxion_rows_from_markdown(r.text, official_url)
                if len(out) >= 10:
                    out["product_list_source"] = "direxion_official_page_via_jina_reader"
                    errors.append(
                        "Direxion 官方 all-etfs 對 Colab 回 403；本次已改由 Jina Reader 轉讀官方頁面。"
                    )
                    return out, errors
                errors.append(f"Direxion Jina Reader 未解析到足夠產品：{official_url}，rows={len(out)}")
            except Exception as e:
                errors.append(f"Direxion Jina Reader 失敗 {official_url}: {e}")

    # 3) 最後使用 Direxion 官方 All ETFs Guide PDF。PDF 仍是動態下載，不是程式內建靜態名單。
    if DIREXION_USE_OFFICIAL_PDF_FALLBACK:
        for pdf_url in DIREXION_OFFICIAL_LIST_PDF_URLS:
            try:
                r = _direxion_http_get(pdf_url, timeout=60, retries=2)
                out = _direxion_rows_from_official_pdf(r.content, r.url)
                if len(out) >= 10:
                    out["product_list_source"] = "direxion_official_all_etfs_guide_pdf"
                    errors.append(
                        "Direxion 官方 all-etfs HTML 無法直接讀取；本次已改用官方 All ETFs Guide PDF。"
                    )
                    return out, errors
                errors.append(f"Direxion 官方 PDF 未解析到足夠產品：{pdf_url}，rows={len(out)}")
            except Exception as e:
                errors.append(f"Direxion 官方 PDF 讀取／解析失敗 {pdf_url}: {e}")

    empty = pd.DataFrame(columns=[
        "etf", "fund_name", "reference_security", "target", "exposure", "reset_period",
        "inception_date", "options_available", "product_url", "source_url", "product_list_source",
    ])
    return empty, errors


def _direxion_fund_segment(text, ticker):
    """從 Pricing & Performance 區段切出單一 ticker 的資料，避免配對 ETF 互相誤抓。"""
    text = clean_text(text)
    low = text.lower()
    idx = low.find("pricing & performance")
    pricing = text[idx:] if idx >= 0 else text
    starts = list(re.finditer(r"\b([A-Z][A-Z0-9]{1,5})\b\s+Direxion\s+Daily", pricing))
    for i, m in enumerate(starts):
        if m.group(1).upper() != ticker.upper():
            continue
        end = starts[i + 1].start() if i + 1 < len(starts) else len(pricing)
        return pricing[m.start():end]
    return pricing


def _direxion_parse_product_page(html, ticker, source_url):
    """解析 Direxion 官方產品頁中單一 ticker 的價格、日期與產品 metadata。"""
    soup = BeautifulSoup(html, "html.parser")
    text = clean_text(soup.get_text(" "))
    segment = _direxion_fund_segment(text, ticker)

    row = {
        "fund_name": "",
        "reference_security": "",
        "target": "",
        "exposure": "",
        "meta_asof": "",
        "product_page_asof_raw": "",
        "nav": pd.NA,
        "closing_price": pd.NA,
        "premium_discount_usd": pd.NA,
        "premium_discount_pct": pd.NA,
        "median_bid_ask_spread_30d_pct": pd.NA,
        "aum_usd": pd.NA,
        "shares_outstanding": pd.NA,
        "inception_date": "",
        "nav_source": "direxion_official_product_page",
        "market_price_source": "direxion_official_product_page",
        "premium_discount_source": "direxion_official_product_page",
        "meta_source": "direxion_official_product_page_fixed_url",
        "shares_outstanding_source": "not_on_direxion_product_page",
        "source_url": source_url,
        "note": "",
        "parse_ok": False,
    }

    # v3.8.38：日期定位回到 v3.8.31 的嚴格方式。
    #
    # 不再接受 segment 裡任意出現的「As of <date>」，因產品頁也可能包含
    # 「As of June 30, 2026」之類的績效／月末基準日期，會誤判成 NAV 日期。
    # 僅接受：
    # 1. 官方共用標題：NAV and Market Price information as of MM/DD/YYYY
    # 2. 單一 ticker 價格列：<TICKER> NAV (Net Asset Value) $... As of Jul 24, 2026
    # 3. 已切出的 ticker segment 內，NAV 欄位緊鄰的 As of 日期。
    strict_date_candidates = [
        (
            text,
            rf"\b{re.escape(ticker)}\b\s+NAV\s*\(Net Asset Value\)\s*\$?[0-9,.]+\s+As of\s+"
            r"([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2}|\d{1,2}/\d{1,2}/20\d{2})",
        ),
        (
            segment,
            r"NAV\s*\(Net Asset Value\)\s*\$?[0-9,.]+\s+As of\s+"
            r"([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2}|\d{1,2}/\d{1,2}/20\d{2})",
        ),
        (
            text,
            r"NAV and Market Price information as of\s+"
            r"(\d{1,2}/\d{1,2}/20\d{2}|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})",
        ),
    ]
    for candidate_text, pat in strict_date_candidates:
        m = re.search(pat, candidate_text, flags=re.I)
        if not m:
            continue
        raw_date = clean_text(m.group(1))
        d = parse_any_date_to_yyyymmdd(raw_date)
        if d:
            row["product_page_asof_raw"] = raw_date
            row["meta_asof"] = yyyymmdd_to_iso(d)
            break

    nav_patterns = [
        r"Net Asset Value\s*\(NAV\)\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"NAV\s*\(Net Asset Value\)\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"Daily NAV\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"\bNAV\b\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
    ]
    for pat in nav_patterns:
        m = re.search(pat, segment, flags=re.I)
        if m:
            row["nav"] = safe_float(m.group(1))
            break

    market_patterns = [
        r"Market Price Closing\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"Market Price\s*\(Closing\)\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"Daily Market Price\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"\bMarket Price\b\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
    ]
    for pat in market_patterns:
        m = re.search(pat, segment, flags=re.I)
        if m:
            row["closing_price"] = safe_float(m.group(1))
            break

    pd_usd_patterns = [
        r"Premium\s*/\s*Discount\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
        r"Premium\s*Discount\s*\$\s*([-+]?\d[\d,]*(?:\.\d+)?)",
    ]
    for pat in pd_usd_patterns:
        m = re.search(pat, segment, flags=re.I)
        if m:
            row["premium_discount_usd"] = safe_float(m.group(1))
            break

    pd_pct_patterns = [
        r"Premium\s*/\s*Discount\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*%",
        r"Premium\s*Discount\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*%",
    ]
    for pat in pd_pct_patterns:
        m = re.search(pat, segment, flags=re.I)
        if m:
            row["premium_discount_pct"] = safe_float(m.group(1))
            break

    spread_patterns = [
        r"30[- ]Day Median Bid[- ]Ask Spread\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*%",
        r"Median Bid[- ]Ask Spread\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*%",
    ]
    for pat in spread_patterns:
        m = re.search(pat, segment, flags=re.I)
        if m:
            row["median_bid_ask_spread_30d_pct"] = safe_float(m.group(1))
            break

    # 基金名稱、Daily Target 與 Inception Date 通常位於產品頁上方的 fund summary。
    full_starts = list(re.finditer(r"\b([A-Z][A-Z0-9]{1,5})\b\s+Direxion\s+Daily", text))
    for i, m in enumerate(full_starts):
        if m.group(1).upper() != ticker.upper():
            continue
        end = full_starts[i + 1].start() if i + 1 < len(full_starts) else min(len(text), m.start() + 2200)
        block = text[m.start():end]

        mn = re.match(
            rf"{re.escape(ticker)}\s+(.+?)(?=\s+Daily Target|\s+Intra-day Value|\s+Daily NAV)",
            block,
            flags=re.I,
        )
        if mn:
            row["fund_name"] = clean_text(mn.group(1))

        mt = re.search(r"Daily Target\s*([-+]?\d+(?:\.\d+)?%)", block, flags=re.I)
        if mt:
            row["target"] = clean_text(mt.group(1))
            tv = _direxion_target_number(row["target"])
            if not pd.isna(tv):
                row["exposure"] = "Long" if float(tv) > 0 else "Short" if float(tv) < 0 else ""

        mi = re.search(r"Inception Date\s+([A-Za-z]{3,9}\.?\s+\d{1,2},?\s+20\d{2})", block, flags=re.I)
        if mi:
            row["inception_date"] = clean_text(mi.group(1))

        mr = re.search(
            r"performance of the (?:common shares of |Class [A-Z] common shares of )?(.+?)(?:\.|, respectively|\))",
            text,
            flags=re.I,
        )
        if mr:
            candidate = clean_text(mr.group(1))
            if 2 <= len(candidate) <= 180:
                row["reference_security"] = candidate
        break

    # 若產品頁未直接解析到 Premium/Discount，仍只使用同一官方頁的 NAV 與 Market Price 反推。
    if pd.isna(row["premium_discount_usd"]) and not pd.isna(row["nav"]) and not pd.isna(row["closing_price"]):
        row["premium_discount_usd"] = float(row["closing_price"]) - float(row["nav"])

    if pd.isna(row["premium_discount_pct"]) and not pd.isna(row["nav"]) and not pd.isna(row["closing_price"]) and float(row["nav"]) != 0:
        row["premium_discount_pct"] = (float(row["closing_price"]) / float(row["nav"]) - 1) * 100
        row["premium_discount_source"] = "derived_direxion_official_market_price_vs_official_nav"
        row["note"] = "官方產品頁未直接解析到 Premium/Discount%，使用官方 Market Price / 官方 NAV - 1 反推。"

    row["parse_ok"] = bool(
        row["meta_asof"]
        and not pd.isna(row["nav"])
        and not pd.isna(row["closing_price"])
        and not pd.isna(row["premium_discount_pct"])
    )
    return row


def _fetch_direxion_page_cache(products):
    urls = sorted({
        clean_text(x)
        for x in products.get("product_url", pd.Series(dtype=str)).tolist()
        if clean_text(x)
    })
    cache = {}
    errors = []

    # v3.8.20 第一優先：curl_cffi 直接讀取固定 Direxion 官方產品頁。
    if DIREXION_USE_CURL_CFFI:
        curl_cache, curl_errors = _direxion_fetch_pages_with_curl_cffi(urls)
        cache.update(curl_cache)
        errors.extend(curl_errors)
        errors.append(
            f"Direxion 固定官方產品頁 curl_cffi：成功 {len(curl_cache)}/{len(urls)} 個 URL。"
        )

    remaining = [url for url in urls if url not in cache]

    # 第二優先：只對 curl_cffi 未取得的頁面使用 Chromium。
    if remaining and DIREXION_USE_BROWSER:
        browser_cache, browser_errors = _direxion_fetch_pages_with_browser(remaining)
        cache.update(browser_cache)
        errors.extend(browser_errors)
        errors.append(
            f"Direxion 剩餘官方產品頁 Chromium：成功 {len(browser_cache)}/{len(remaining)} 個 URL。"
        )

    remaining = [url for url in urls if url not in cache]
    if not remaining:
        return cache, errors

    # 最後才以一般 requests/Jina 重試相同 Direxion 官方 URL。
    def worker(url):
        direct_error = ""
        try:
            r = _direxion_http_get(url, timeout=35, retries=1)
            return url, r.text, r.url, ""
        except Exception as e:
            direct_error = str(e)

        if DIREXION_USE_JINA_READER_FALLBACK:
            reader_urls = [_direxion_reader_url(url)]
            if "www.direxion.com/" in url:
                alt_official = url.replace("www.direxion.com/", "direxion.com/", 1)
                reader_urls.append(_direxion_reader_url(alt_official))
            last_reader_error = ""
            for reader_url in dict.fromkeys(reader_urls):
                try:
                    r = http_get(reader_url, timeout=45, retries=1)
                    return url, r.text, url, "curl_cffi／Chromium 失敗後改以 Jina Reader 轉讀 Direxion 官方頁。"
                except Exception as e:
                    last_reader_error = str(e)
            raise RuntimeError(f"direct={direct_error}; jina={last_reader_error}")

        raise RuntimeError(direct_error)

    fallback_failed = {}
    with ThreadPoolExecutor(max_workers=max(1, min(int(DIREXION_MAX_WORKERS), len(remaining)))) as executor:
        futures = {executor.submit(worker, url): url for url in remaining}
        for future in as_completed(futures):
            url = futures[future]
            try:
                original, html, final_url, warning = future.result()
                cache[original] = (html, final_url)
                if warning:
                    errors.append(f"{url}: {warning}")
            except Exception as e:
                fallback_failed[url] = str(e)

    if fallback_failed:
        failed_names = [u.rstrip('/').split('/')[-1] for u in fallback_failed]
        errors.append(
            f"Direxion 官方產品頁最終失敗 {len(fallback_failed)}/{len(urls)} 個 URL："
            + ", ".join(failed_names)
        )

    return cache, errors


def _direxion_csv_number(x):
    """解析 Direxion CSV 的金額／股數，支援逗號、$、括號負數與 K/M/B/T。"""
    s = clean_text(x)
    if not s:
        return pd.NA
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("() ")
    m = re.search(r"([-+]?\$?\s*\d[\d,]*(?:\.\d+)?)\s*([KMBT]?)\b", s, flags=re.I)
    if not m:
        return pd.NA
    raw = m.group(1).replace("$", "").replace(",", "").replace(" ", "")
    try:
        value = float(raw)
    except Exception:
        return pd.NA
    scale = {"": 1.0, "K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}.get(m.group(2).upper(), 1.0)
    value *= scale
    if negative:
        value = -abs(value)
    return value


def _direxion_csv_pct(x):
    s = clean_text(x)
    if not s:
        return pd.NA
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("() ")
    v = to_number(s)
    if pd.isna(v):
        return pd.NA
    v = float(v)
    if negative:
        v = -abs(v)
    return v


def _direxion_decode_csv(content):
    if isinstance(content, str):
        return content.lstrip("\ufeff")
    for enc in ["utf-8-sig", "utf-8", "cp1252", "latin-1"]:
        try:
            return bytes(content).decode(enc).lstrip("\ufeff")
        except Exception:
            continue
    return bytes(content).decode("utf-8", errors="replace").lstrip("\ufeff")


def _direxion_normalize_response_headers(headers):
    """將 requests／curl_cffi response headers 統一成小寫字典。"""
    out = {}
    try:
        items = headers.items()
    except Exception:
        items = []
    for key, value in items:
        k = clean_text(key).lower()
        if k:
            out[k] = clean_text(value)
    return out


def _direxion_holdings_csv_get(ticker):
    """
    只連線到 Direxion 官方 holdings CSV；curl_cffi 失敗後才用一般 requests。

    v3.8.35：回傳 content／final_url／response headers。
    日期判斷只使用 CSV 的 TradeDate 欄位；response headers 不作日期備援。
    """
    ticker = clean_text(ticker).upper()
    url = DIREXION_HOLDINGS_CSV_URL_TEMPLATE.format(ticker=ticker)
    errors = []
    headers = {
        "Accept": "text/csv,application/csv,text/plain,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": DIREXION_SELECTED_PRODUCT_URLS.get(ticker, "https://www.direxion.com/"),
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }

    if DIREXION_USE_CURL_CFFI:
        try:
            from curl_cffi import requests as curl_requests
            last_err = None
            for attempt in range(1, max(1, int(DIREXION_HOLDINGS_CSV_MAX_RETRIES)) + 1):
                try:
                    r = curl_requests.get(
                        url,
                        headers=headers,
                        impersonate=DIREXION_CURL_IMPERSONATE,
                        timeout=float(DIREXION_HOLDINGS_CSV_TIMEOUT),
                        allow_redirects=True,
                    )
                    status = int(getattr(r, "status_code", 0) or 0)
                    content = getattr(r, "content", b"") or b""
                    text_preview = _direxion_decode_csv(content)[:300].lower()
                    if status >= 400:
                        raise RuntimeError(f"HTTP {status}")
                    if len(content) < 20:
                        raise RuntimeError(f"CSV 內容過短：{len(content)} bytes")
                    if "<html" in text_preview or "<!doctype" in text_preview:
                        raise RuntimeError("回傳 HTML 而非 CSV")
                    response_headers = _direxion_normalize_response_headers(
                        getattr(r, "headers", {})
                    )
                    return (
                        content,
                        clean_text(str(getattr(r, "url", ""))) or url,
                        response_headers,
                    )
                except Exception as e:
                    last_err = e
                    if attempt < int(DIREXION_HOLDINGS_CSV_MAX_RETRIES):
                        time.sleep(0.6 * attempt)
            errors.append(f"curl_cffi={last_err}")
        except Exception as e:
            errors.append(f"curl_cffi_init={e}")

    try:
        r = SESSION.get(
            url,
            headers={**_direxion_request_headers(referer=headers["Referer"]), **headers},
            timeout=float(DIREXION_HOLDINGS_CSV_TIMEOUT),
            allow_redirects=True,
        )
        r.raise_for_status()
        content = r.content or b""
        text_preview = _direxion_decode_csv(content)[:300].lower()
        if len(content) < 20:
            raise RuntimeError(f"CSV 內容過短：{len(content)} bytes")
        if "<html" in text_preview or "<!doctype" in text_preview:
            raise RuntimeError("回傳 HTML 而非 CSV")
        return (
            content,
            clean_text(r.url) or url,
            _direxion_normalize_response_headers(r.headers),
        )
    except Exception as e:
        errors.append(f"requests={e}")

    raise RuntimeError("；".join(errors))

def _direxion_find_csv_header(rows):
    market_aliases = {
        "marketvalue", "marketvalueusd", "currentmarketvalue", "marketval", "valueusd",
    }
    weight_aliases = {
        "weight", "weightpct", "weightpercent", "percentofnetassets", "pctofnetassets",
        "percentageofnetassets", "netassetspercent", "netassets", "ofnetassets",
        "percentoffund", "pctoffund", "portfolioweight",
    }
    shares_aliases = {"shares", "sharesheld", "quantity", "parvalue", "sharesparvalue"}

    best = None
    for idx, row in enumerate(rows[:80]):
        norms = [re.sub(r"[^a-z0-9]+", "", clean_text(c).lower()) for c in row]
        market_idx = next((i for i, n in enumerate(norms) if n in market_aliases or "marketvalue" in n), None)
        weight_idx = next((i for i, n in enumerate(norms) if n in weight_aliases or ("netassets" in n and ("percent" in n or "pct" in n))), None)
        shares_idx = next((i for i, n in enumerate(norms) if n in shares_aliases), None)
        ticker_idx = next((i for i, n in enumerate(norms) if n in {"ticker", "symbol"}), None)
        name_idx = next((i for i, n in enumerate(norms) if n in {"name", "description", "securityname", "holdingname"}), None)
        score = sum(x is not None for x in [market_idx, weight_idx, shares_idx, ticker_idx, name_idx])
        if market_idx is not None and (weight_idx is not None or shares_idx is not None) and score >= 2:
            candidate = (score, idx, market_idx, weight_idx, shares_idx)
            if best is None or candidate[0] > best[0]:
                best = candidate
    if best is None:
        return None
    _, idx, market_idx, weight_idx, shares_idx = best
    return {
        "header_idx": idx,
        "market_idx": market_idx,
        "weight_idx": weight_idx,
        "shares_idx": shares_idx,
    }


def _direxion_csv_explicit_value(rows, labels, value_type="number"):
    labels = {re.sub(r"[^a-z0-9]+", "", x.lower()) for x in labels}
    scan_rows = rows[:80] + (rows[-80:] if len(rows) > 80 else [])
    for row in scan_rows:
        for i, cell in enumerate(row):
            raw = clean_text(cell)
            norm = re.sub(r"[^a-z0-9]+", "", raw.lower())
            if norm in labels:
                for nxt in row[i + 1:]:
                    if clean_text(nxt):
                        val = _direxion_csv_number(nxt) if value_type == "number" else _direxion_csv_pct(nxt)
                        if not pd.isna(val):
                            return float(val)
            for label in labels:
                if norm.startswith(label) and norm != label:
                    suffix = re.sub(r"(?i)^.*?(?:[:=])", "", raw)
                    val = _direxion_csv_number(suffix) if value_type == "number" else _direxion_csv_pct(suffix)
                    if not pd.isna(val):
                        return float(val)
    return pd.NA


def _direxion_csv_trade_date(rows):
    """
    從 Direxion 官方 holdings CSV 的 TradeDate 欄位取得資料日期。

    嚴格規則：
    1) 必須找到欄名正規化後等於 tradedate 的欄位。
    2) 只讀取該欄位資料列，不使用其他日期文字或 HTTP response headers。
    3) 所有可解析 TradeDate 必須是同一天；若出現多個日期則拒絕。
    4) 回傳 (YYYY/MM/DD, raw_values, status)。
    """
    header_idx = None
    trade_date_idx = None

    for idx, row in enumerate(rows[:100]):
        norms = [
            re.sub(r"[^a-z0-9]+", "", clean_text(cell).lower())
            for cell in row
        ]
        if "tradedate" in norms:
            header_idx = idx
            trade_date_idx = norms.index("tradedate")
            break

    if header_idx is None or trade_date_idx is None:
        return "", "", "trade_date_column_missing"

    parsed_dates = []
    raw_values = []

    for row in rows[header_idx + 1:]:
        if trade_date_idx >= len(row):
            continue

        raw = clean_text(row[trade_date_idx])
        if not raw:
            continue

        # 避免頁尾或重複表頭被當成日期。
        norm = re.sub(r"[^a-z0-9]+", "", raw.lower())
        if norm == "tradedate":
            continue

        parsed = parse_any_date_to_yyyymmdd(raw)
        if not parsed:
            continue

        raw_values.append(raw)
        parsed_dates.append(parsed)

    unique_dates = sorted(set(parsed_dates))
    unique_raw = list(dict.fromkeys(raw_values))

    if not unique_dates:
        return "", " | ".join(unique_raw[:10]), "trade_date_value_missing_or_unparseable"

    if len(unique_dates) != 1:
        return (
            "",
            " | ".join(unique_raw[:10]),
            "multiple_trade_dates:" + ",".join(unique_dates),
        )

    return (
        yyyymmdd_to_iso(unique_dates[0]),
        " | ".join(unique_raw[:10]),
        "ok",
    )


def _fetch_direxion_holdings_csv_enrichment(ticker):
    """
    只從 Direxion 官方 holdings/<ticker>.csv 取得明確 Shares Outstanding。

    v3.8.38 規則：
    - CSV TradeDate 仍解析並保留供檢視。
    - TradeDate 不參與任何日期驗證，也不影響是否採用 Shares Outstanding。
    - 不以 Market Value 合計、權重或其他資料反推股數。
    """
    ticker = clean_text(ticker).upper()
    url = DIREXION_HOLDINGS_CSV_URL_TEMPLATE.format(ticker=ticker)
    result = {
        "shares_outstanding": pd.NA,
        "shares_outstanding_source": "not_available",
        "holdings_csv_asof": "",
        "holdings_csv_asof_source": "",
        "holdings_csv_trade_date_raw": "",
        "holdings_csv_url": url,
        "note": "",
        "ok": False,
    }
    if not ticker or not DIREXION_USE_HOLDINGS_CSV_ENRICHMENT:
        return result

    try:
        content, final_url, _response_headers = _direxion_holdings_csv_get(ticker)
        result["holdings_csv_url"] = final_url
        csv_text = _direxion_decode_csv(content)
        reader = csv.reader(io.StringIO(csv_text))
        rows = []
        for row in reader:
            cleaned = [clean_text(c) for c in row]
            if any(cleaned):
                rows.append(cleaned)
        if not rows:
            raise RuntimeError("CSV 無可解析資料列")

        trade_date_asof, trade_date_raw, trade_date_status = _direxion_csv_trade_date(rows)
        result["holdings_csv_asof"] = trade_date_asof
        result["holdings_csv_trade_date_raw"] = trade_date_raw
        result["holdings_csv_asof_source"] = (
            "direxion_holdings_csv_TradeDate_informational_only"
            if trade_date_status == "ok"
            else f"{trade_date_status}_informational_only"
        )

        explicit_shares = _direxion_csv_explicit_value(
            rows,
            {
                "Shares Outstanding",
                "Outstanding Shares",
                "Fund Shares Outstanding",
            },
        )

        notes = []
        if not pd.isna(explicit_shares) and float(explicit_shares) > 0:
            result["shares_outstanding"] = float(explicit_shares)
            result["shares_outstanding_source"] = (
                "direxion_holdings_csv_explicit_shares_outstanding_no_TradeDate_check"
            )
            result["ok"] = True
            notes.append("Shares Outstanding 直接取自 Direxion 官方 holdings CSV")
        else:
            notes.append("Direxion 官方 holdings CSV 未解析到明確 Shares Outstanding")

        if result["holdings_csv_asof"]:
            notes.append(
                f"TradeDate={result['holdings_csv_asof']}（僅供檢視，不作日期檢查）"
            )
        else:
            notes.append(
                f"TradeDate 無唯一有效日期（{result['holdings_csv_asof_source']}）；仍不影響股數採用規則"
            )
        result["note"] = "；".join(notes)
        return result
    except Exception as e:
        result["note"] = f"Direxion 官方 holdings CSV 讀取失敗：{e}"
        return result


def fetch_direxion_nav_meta(product_row, page_cache=None, expected_asof=None):
    ticker = clean_text(product_row.get("etf", "")).upper()
    product_url = clean_text(product_row.get("product_url", ""))
    expected_yyyymmdd = parse_any_date_to_yyyymmdd(expected_asof) if expected_asof else ""
    expected_iso = yyyymmdd_to_iso(expected_yyyymmdd) if expected_yyyymmdd else ""

    base = {
        "etf": ticker,
        "issuer": "Direxion",
        "fund_name": clean_text(product_row.get("fund_name", "")),
        "reference_security": clean_text(product_row.get("reference_security", "")),
        "target": clean_text(product_row.get("target", "")),
        "exposure": clean_text(product_row.get("exposure", "")),
        "reset_period": clean_text(product_row.get("reset_period", "Daily")) or "Daily",
        "inception_date": clean_text(product_row.get("inception_date", "")),
        "options_available": clean_text(product_row.get("options_available", "")),
        "product_url": product_url,
        "product_list_source": clean_text(product_row.get("product_list_source", "")),
    }

    best = {
        "meta_asof": "",
        "expected_meta_asof": expected_iso,
        "product_page_asof_raw": "",
        "official_page_date_check": "not_checked",
        "nav": pd.NA,
        "closing_price": pd.NA,
        "premium_discount_usd": pd.NA,
        "premium_discount_pct": pd.NA,
        "median_bid_ask_spread_30d_pct": pd.NA,
        "aum_usd": pd.NA,
        "shares_outstanding": pd.NA,
        "holdings_csv_shares_outstanding": pd.NA,
        "inception_date": "",
        "nav_source": "not_available_direxion_official_product_page",
        "market_price_source": "not_available_direxion_official_product_page",
        "aum_source": "not_available",
        "premium_discount_source": "not_available_direxion_official_product_page",
        "meta_source": "direxion_product_page_unavailable",
        "shares_outstanding_source": "not_available",
        "shares_date_check": "TradeDate_not_used",
        "source_url": product_url or DIREXION_PRODUCT_LIST_URL,
        "holdings_csv_asof": "",
        "holdings_csv_asof_source": "",
        "holdings_csv_trade_date_raw": "",
        "holdings_csv_url": DIREXION_HOLDINGS_CSV_URL_TEMPLATE.format(ticker=ticker),
        "note": "",
        "parse_ok": False,
    }

    official = None
    if product_url and page_cache and product_url in page_cache:
        try:
            html, final_url = page_cache[product_url]
            official = _direxion_parse_product_page(html, ticker, final_url)
            best.update(official)
        except Exception as e:
            best["note"] = f"Direxion 官方 product page 解析失敗：{e}"

    page_yyyymmdd = parse_any_date_to_yyyymmdd(best.get("meta_asof", ""))
    if expected_yyyymmdd and page_yyyymmdd == expected_yyyymmdd:
        best["official_page_date_check"] = (
            f"matched:product_page={page_yyyymmdd},snapshot={expected_yyyymmdd}"
        )
        date_ok = True
    elif expected_yyyymmdd and page_yyyymmdd:
        best["official_page_date_check"] = (
            f"mismatch:product_page={page_yyyymmdd},snapshot={expected_yyyymmdd}"
        )
        date_ok = False
    elif expected_yyyymmdd and not page_yyyymmdd:
        best["official_page_date_check"] = (
            f"unverified:product_page_date_missing,snapshot={expected_yyyymmdd}"
        )
        date_ok = False
    else:
        best["official_page_date_check"] = (
            f"not_required:product_page={page_yyyymmdd or 'missing'}"
        )
        date_ok = bool(page_yyyymmdd)

    page_values_ok = bool(best.get("parse_ok", False))
    accept_page = page_values_ok and (
        date_ok or not DIREXION_REQUIRE_PRODUCT_PAGE_DATE_MATCH
    )

    if accept_page:
        best["nav_source"] = "direxion_official_product_page"
        best["market_price_source"] = "direxion_official_product_page"
        best["premium_discount_source"] = clean_text(
            best.get("premium_discount_source", "")
        ) or "direxion_official_product_page"

        # 股數直接採官方 holdings CSV；TradeDate 不參與驗證。
        enrichment = _fetch_direxion_holdings_csv_enrichment(ticker)
        best["holdings_csv_asof"] = clean_text(enrichment.get("holdings_csv_asof", ""))
        best["holdings_csv_asof_source"] = clean_text(
            enrichment.get("holdings_csv_asof_source", "")
        )
        best["holdings_csv_trade_date_raw"] = clean_text(
            enrichment.get("holdings_csv_trade_date_raw", "")
        )
        best["holdings_csv_url"] = (
            clean_text(enrichment.get("holdings_csv_url", ""))
            or best["holdings_csv_url"]
        )

        raw_shares = enrichment.get("shares_outstanding", pd.NA)
        if not pd.isna(raw_shares):
            best["holdings_csv_shares_outstanding"] = float(raw_shares)
            best["shares_outstanding"] = float(raw_shares)
            best["shares_outstanding_source"] = clean_text(
                enrichment.get("shares_outstanding_source", "")
            ) or "direxion_holdings_csv_explicit_shares_outstanding_no_TradeDate_check"
            best["shares_date_check"] = "accepted_without_TradeDate_check"
        else:
            best["shares_date_check"] = "TradeDate_not_used_but_shares_missing"

        if (
            not pd.isna(best.get("nav", pd.NA))
            and not pd.isna(best.get("shares_outstanding", pd.NA))
        ):
            best["aum_usd"] = float(best["nav"]) * float(best["shares_outstanding"])
            best["aum_source"] = (
                "derived_direxion_official_nav_x_direxion_holdings_csv_shares"
            )

        if clean_text(enrichment.get("note", "")):
            best["note"] = (
                clean_text(best.get("note", ""))
                + " "
                + clean_text(enrichment["note"])
                + "。"
            ).strip()

        source_parts = ["direxion_official_product_page"]
        if enrichment.get("ok"):
            source_parts.append("direxion_official_holdings_csv")
        best["meta_source"] = "+".join(source_parts)
    else:
        # 日期錯誤或產品頁價格解析不完整時，不記錄任何價格、股數或 AUM。
        # meta_asof 與日期檢查欄位仍保留，方便確認官網目前停在哪一天。
        for key in [
            "nav",
            "closing_price",
            "premium_discount_usd",
            "premium_discount_pct",
            "median_bid_ask_spread_30d_pct",
            "aum_usd",
            "shares_outstanding",
            "holdings_csv_shares_outstanding",
        ]:
            best[key] = pd.NA
        best["nav_source"] = "rejected_product_page_date_or_values"
        best["market_price_source"] = "rejected_product_page_date_or_values"
        best["premium_discount_source"] = "rejected_product_page_date_or_values"
        best["aum_source"] = "not_calculated_product_page_date_or_values_rejected"
        best["shares_outstanding_source"] = "not_fetched_product_page_date_or_values_rejected"
        best["shares_date_check"] = "not_fetched_until_product_page_date_matches"
        best["meta_source"] = "direxion_official_product_page_rejected"

        reason = []
        if not page_values_ok:
            reason.append("官方產品頁未完整解析 NAV／Market Price／Premium-Discount")
        if DIREXION_REQUIRE_PRODUCT_PAGE_DATE_MATCH and not date_ok:
            reason.append(f"官方產品頁日期檢查未通過（{best['official_page_date_check']}）")
        best["note"] = (
            clean_text(best.get("note", ""))
            + (" " if clean_text(best.get("note", "")) else "")
            + "；".join(reason)
            + "；本次不記錄價格、Shares Outstanding 或 AUM。"
        ).strip()

    if accept_page and pd.isna(best.get("shares_outstanding", pd.NA)):
        best["note"] = (
            clean_text(best.get("note", ""))
            + " Direxion 官方 holdings CSV 本次未取得 Shares Outstanding。"
        ).strip()
    if accept_page and pd.isna(best.get("aum_usd", pd.NA)):
        best["note"] = (
            clean_text(best.get("note", ""))
            + " AUM 未計算；公式固定為 Direxion 官方 NAV × Direxion 官方 Shares Outstanding。"
        ).strip()

    for key in ["fund_name", "reference_security", "target", "exposure", "inception_date"]:
        if clean_text(best.get(key, "")):
            base[key] = clean_text(best.get(key, ""))
        best.pop(key, None)
    best.pop("parse_ok", None)

    result = {**base, **best}
    result["fetched_at_taipei"] = datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")
    return result


def _filter_direxion_selected_tech_products(products, errors=None):
    """
    只保留指定 Direxion 科技清單，並強制使用固定的官方產品頁 URL。

    產品列直接由固定 URL 表建立；傳入 products 僅為相容舊函式呼叫，
    NAV／Market Price／Premium-Discount 不再依賴 all-etfs 或 PDF。
    """
    errors = errors if errors is not None else []
    expected_cols = [
        "etf", "fund_name", "reference_security", "target", "exposure", "reset_period",
        "inception_date", "options_available", "product_url", "source_url", "product_list_source",
    ]

    if products is None or products.empty or "etf" not in products.columns:
        out = pd.DataFrame({"etf": DIREXION_SELECTED_TECH_ETFS})
        metadata_hits = 0
        # 正常流程即直接使用固定官方產品頁，不視為錯誤。
    else:
        source = products.copy()
        source["etf"] = source["etf"].apply(lambda x: clean_text(x).upper())
        source = source[source["etf"].isin(DIREXION_SELECTED_TECH_ETF_SET)].copy()
        source = source.drop_duplicates("etf", keep="first")
        metadata_hits = int(source["etf"].nunique())

        # 以指定清單為主表，確保官方清單暫時少列時仍會直接嘗試產品頁。
        out = pd.DataFrame({"etf": DIREXION_SELECTED_TECH_ETFS}).merge(
            source,
            on="etf",
            how="left",
            suffixes=("", "_source"),
        )

    for col in expected_cols:
        if col not in out.columns:
            out[col] = ""

    # v3.8.18 核心修正：product_url 一律由固定官方 URL 表覆寫。
    out["product_url"] = out["etf"].map(DIREXION_SELECTED_PRODUCT_URLS).fillna("")
    out["source_url"] = out["product_url"]
    out["product_list_source"] = out["product_list_source"].apply(clean_text)
    out["product_list_source"] = out["product_list_source"].where(
        out["product_list_source"] != "",
        "direxion_fixed_official_product_url",
    )
    out["reset_period"] = out["reset_period"].apply(clean_text)
    out["reset_period"] = out["reset_period"].where(out["reset_period"] != "", "Daily")

    missing_urls = out.loc[out["product_url"].apply(clean_text) == "", "etf"].tolist()
    if missing_urls:
        errors.append("Direxion 固定官方 URL 缺少：" + ", ".join(missing_urls))

    order_map = {ticker: idx for idx, ticker in enumerate(DIREXION_SELECTED_TECH_ETFS)}
    out["_selected_order"] = out["etf"].map(order_map)
    out = out.sort_values(["_selected_order", "etf"]).drop(columns=["_selected_order"]).reset_index(drop=True)

    errors.append(
        f"Direxion 已直接使用固定官方產品頁 URL：{len(out)}/{len(DIREXION_SELECTED_TECH_ETFS)} 檔；"
        f"共 {out['product_url'].nunique()} 個官方產品頁。"
    )
    return out[expected_cols]

def fetch_all_direxion_meta(expected_asof=None):
    # 直接由固定的 Direxion 官方產品頁建立 64 檔產品列。
    # expected_asof 由本次 leveraged snapshot 日期傳入，作為官方產品頁 As of 的唯一日期門檻。
    list_errors = []
    products = _filter_direxion_selected_tech_products(None, list_errors)
    if products.empty:
        return pd.DataFrame(), list_errors

    page_cache, page_errors = _fetch_direxion_page_cache(products)
    errors = list_errors + page_errors
    rows = []
    with ThreadPoolExecutor(max_workers=max(1, int(DIREXION_MAX_WORKERS))) as executor:
        futures = {
            executor.submit(
                fetch_direxion_nav_meta,
                row,
                page_cache,
                expected_asof,
            ): clean_text(row.get("etf", ""))
            for _, row in products.iterrows()
        }
        for future in as_completed(futures):
            ticker = futures[future]
            try:
                rows.append(future.result())
            except Exception as e:
                rows.append({
                    "etf": ticker,
                    "issuer": "Direxion",
                    "fund_name": clean_text(products.loc[products["etf"] == ticker, "fund_name"].iloc[0]) if ticker in products["etf"].values else "",
                    "meta_asof": "",
                    "expected_meta_asof": yyyymmdd_to_iso(expected_asof) if expected_asof else "",
                    "product_page_asof_raw": "",
                    "official_page_date_check": "worker_error",
                    "nav": pd.NA,
                    "closing_price": pd.NA,
                    "premium_discount_usd": pd.NA,
                    "premium_discount_pct": pd.NA,
                    "median_bid_ask_spread_30d_pct": pd.NA,
                    "aum_usd": pd.NA,
                    "shares_outstanding": pd.NA,
                    "nav_source": "direxion_worker_error",
                    "market_price_source": "direxion_worker_error",
                    "aum_source": "direxion_worker_error",
                    "premium_discount_source": "direxion_worker_error",
                    "meta_source": "direxion_worker_error",
                    "shares_outstanding_source": "direxion_worker_error",
                    "holdings_csv_shares_outstanding": pd.NA,
                    "shares_date_check": "worker_error",
                    "holdings_csv_asof": "",
                    "holdings_csv_asof_source": "",
                    "holdings_csv_trade_date_raw": "",
                    "holdings_csv_url": DIREXION_HOLDINGS_CSV_URL_TEMPLATE.format(ticker=ticker),
                    "source_url": DIREXION_PRODUCT_LIST_URL,
                    "note": str(e),
                    "fetched_at_taipei": datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                })

    df = pd.DataFrame(rows)
    if not df.empty:
        df["etf"] = df["etf"].apply(lambda x: clean_text(x).upper())
        df = df[df["etf"].isin(DIREXION_SELECTED_TECH_ETF_SET)].copy()
        order_map = {ticker: idx for idx, ticker in enumerate(DIREXION_SELECTED_TECH_ETFS)}
        df["_selected_order"] = df["etf"].map(order_map)
        df = df.sort_values(["_selected_order", "etf"]).drop(columns=["_selected_order"]).reset_index(drop=True)
    return df, errors


def fetch_direxion_snapshot(snapshot_date):
    """抓取 Direxion 官方資料；官方產品頁日期正確才記錄該列完整數值。"""
    snapshot_date = normalize_date_input(snapshot_date)
    df, errors = fetch_all_direxion_meta(snapshot_date)
    if df.empty:
        raise RuntimeError("Direxion 官方槓桿／反向 ETF 清單與資料全部抓取失敗：" + "；".join(errors[-3:]))
    df.insert(1, "snapshot_date", snapshot_date)

    if "official_page_date_check" in df.columns:
        matched_count = int(
            df["official_page_date_check"]
            .fillna("")
            .astype(str)
            .str.startswith("matched:")
            .sum()
        )
        if matched_count < len(df):
            errors.append(
                f"Direxion 共 {len(df)} 檔，其中 {len(df) - matched_count} 檔官方產品頁 As of 未等於快照日期 {snapshot_date} 或價格解析不完整；該列價格、股數與 AUM 已留空，請查看 official_page_date_check／note。"
            )

    missing_count = int(df["shares_outstanding"].isna().sum()) if "shares_outstanding" in df.columns else len(df)
    if missing_count:
        errors.append(
            f"Direxion 共 {len(df)} 檔，其中 {missing_count} 檔未記錄 Shares Outstanding；CSV TradeDate 不作日期檢查，請查看 official_page_date_check／shares_date_check／note。"
        )
    return df, errors


# ============================================================
# 4H. v3.8.45：TradR + Direxion + Roundhill + REX/T-REX + GraniteShares 僅讀寫合併槓桿 ETF 每日快照
# ============================================================


def leveraged_snapshot_file_path(output_dir, snapshot_date):
    d = normalize_date_input(snapshot_date)
    return os.path.join(output_dir, f"{LEVERAGED_SNAPSHOT_PREFIX}_{d}.csv")


def _normalize_leveraged_snapshot_frame(df, default_issuer, snapshot_date):
    """統一合併前的必要欄位，不改動各發行商原有欄位內容。"""
    if df is None or df.empty:
        return pd.DataFrame()

    out = df.copy()
    if "etf" not in out.columns:
        out["etf"] = ""
    out["etf"] = out["etf"].apply(lambda x: clean_text(x).upper())

    if "issuer" not in out.columns:
        out["issuer"] = default_issuer
    else:
        out["issuer"] = out["issuer"].fillna("").apply(clean_text)
        out.loc[out["issuer"] == "", "issuer"] = default_issuer

    if "snapshot_date" not in out.columns:
        insert_at = 1 if "etf" in out.columns else 0
        out.insert(insert_at, "snapshot_date", normalize_date_input(snapshot_date))
    else:
        out["snapshot_date"] = out["snapshot_date"].fillna("").apply(clean_text)
        out.loc[out["snapshot_date"] == "", "snapshot_date"] = normalize_date_input(snapshot_date)

    return out


def save_combined_leveraged_snapshot(output_dir, snapshot_date, tradr_df=None, direxion_df=None, roundhill_df=None, rex_df=None, granite_df=None):
    """
    將 TradR、Direxion、Roundhill、REX/T-REX 與 GraniteShares 快照合併輸出：
    leveraged_etf_meta_<DATE>.csv

    欄位採各 DataFrame 的聯集；順序為 TradR、Direxion、Roundhill、REX/T-REX、GraniteShares。
    """
    snapshot_date = normalize_date_input(snapshot_date)
    frames = []

    tradr_part = _normalize_leveraged_snapshot_frame(tradr_df, "TradR", snapshot_date)
    if not tradr_part.empty:
        frames.append(tradr_part)

    direxion_part = _normalize_leveraged_snapshot_frame(direxion_df, "Direxion", snapshot_date)
    if not direxion_part.empty:
        frames.append(direxion_part)

    roundhill_part = _normalize_leveraged_snapshot_frame(roundhill_df, "Roundhill", snapshot_date)
    if not roundhill_part.empty:
        frames.append(roundhill_part)

    rex_part = _normalize_leveraged_snapshot_frame(rex_df, "REX/T-REX", snapshot_date)
    if not rex_part.empty:
        frames.append(rex_part)

    granite_part = _normalize_leveraged_snapshot_frame(granite_df, "GraniteShares", snapshot_date)
    if not granite_part.empty:
        frames.append(granite_part)

    if not frames:
        raise RuntimeError("TradR、Direxion、Roundhill、REX/T-REX 與 GraniteShares 快照皆為空，無法建立合併槓桿 ETF 快照。")

    combined = pd.concat(frames, ignore_index=True, sort=False)

    # 將辨識欄位移到最前面，其餘欄位維持首次出現順序。
    preferred = ["issuer", "etf", "snapshot_date", "meta_asof", "fund_name"]
    front = [c for c in preferred if c in combined.columns]
    rest = [c for c in combined.columns if c not in front]
    combined = combined[front + rest]

    path = leveraged_snapshot_file_path(output_dir, snapshot_date)
    combined.to_csv(path, index=False, encoding="utf-8-sig")
    return combined, path


def load_combined_leveraged_snapshot(output_dir, snapshot_date):
    """只讀取 leveraged_etf_meta_<DATE>.csv；不再讀取任何分開快照。"""
    snapshot_date = normalize_date_input(snapshot_date)
    path = leveraged_snapshot_file_path(output_dir, snapshot_date)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"找不到合併槓桿 ETF 快照：{path}。"
            "請先在該日期執行『抓取並保存最新快照』。"
        )

    df = pd.read_csv(path, encoding="utf-8-sig")
    if "issuer" not in df.columns:
        raise RuntimeError(f"合併槓桿 ETF 快照缺少 issuer 欄位：{path}")
    if "etf" not in df.columns:
        raise RuntimeError(f"合併槓桿 ETF 快照缺少 etf 欄位：{path}")

    df["issuer"] = df["issuer"].fillna("").apply(clean_text)
    df["etf"] = df["etf"].apply(lambda x: clean_text(x).upper())
    return df, path


# ============================================================
# 5. 儲存每日快照：holdings / meta 分開存，檔名使用 META_ASOF
# ============================================================


def meta_asof_file_paths(output_dir, meta_asof):
    """
    檔名日期使用 SSGA meta_asof，例如：
    <SNAPSHOT_PREFIX>_holdings_20260625.csv
    <SNAPSHOT_PREFIX>_meta_20260625.csv
    """
    meta_asof_key = normalize_date_input(meta_asof)
    holdings_file = os.path.join(output_dir, f"{SNAPSHOT_PREFIX}_holdings_{meta_asof_key}.csv")
    meta_file = os.path.join(output_dir, f"{SNAPSHOT_PREFIX}_meta_{meta_asof_key}.csv")
    return holdings_file, meta_file


# 向下相容：load_snapshot / compare 流程仍呼叫 snapshot_file_paths，但實際意義已改為 META_ASOF。
def snapshot_file_paths(output_dir, meta_asof):
    return meta_asof_file_paths(output_dir, meta_asof)


def _collect_date_keys(values):
    keys = []
    for v in values:
        d = parse_any_date_to_yyyymmdd(v)
        if d:
            keys.append(d)
    return keys


def resolve_file_meta_asof(meta_df, holdings_df):
    """
    決定本次輸出的 META_ASOF 檔名日期。
    優先順序：
    1) meta_df.meta_asof，也就是 SSGA Fund Net Asset Value as of 日期
    2) holdings_df.holding_asof，避免 meta_asof 解析失敗時無法存檔
    3) 今日日期 fallback，並明確在 note 顯示警告
    """
    warnings = []

    meta_dates = []
    if meta_df is not None and not meta_df.empty and "meta_asof" in meta_df.columns:
        meta_dates = _collect_date_keys(meta_df["meta_asof"].dropna().tolist())

    holding_dates = []
    if holdings_df is not None and not holdings_df.empty and "holding_asof" in holdings_df.columns:
        holding_dates = _collect_date_keys(holdings_df["holding_asof"].dropna().tolist())

    if meta_dates:
        uniq = sorted(set(meta_dates))
        if len(uniq) > 1:
            warnings.append(f"不同 ETF 的 meta_asof 不完全一致：{', '.join(uniq)}；本次檔名使用最新日期 {uniq[-1]}。")
        return uniq[-1], warnings

    if holding_dates:
        uniq = sorted(set(holding_dates))
        if len(uniq) > 1:
            warnings.append(f"meta_asof 解析失敗，且 holding_asof 不完全一致：{', '.join(uniq)}；本次檔名使用最新日期 {uniq[-1]}。")
        warnings.append("meta_asof 解析失敗，本次檔名暫用 holding_asof。請檢查 meta_raw 的 note/source_url。")
        return uniq[-1], warnings

    fallback = TODAY.strftime("%Y%m%d")
    warnings.append(f"meta_asof / holding_asof 都無法解析，本次檔名暫用今日日期 {fallback}。請檢查 SSGA 網頁或 XLSX 格式是否改版。")
    return fallback, warnings


def resolve_file_holding_asof(holdings_df):
    """
    決定 holdings 檔名日期。
    使用 XLSX 內部 Holdings: As of 日期，不再強迫等於 META_ASOF。
    """
    warnings = []

    holding_dates = []
    if holdings_df is not None and not holdings_df.empty and "holding_asof" in holdings_df.columns:
        holding_dates = _collect_date_keys(holdings_df["holding_asof"].dropna().tolist())

    if holding_dates:
        uniq = sorted(set(holding_dates))
        if len(uniq) > 1:
            warnings.append(
                f"不同 ETF 的 holding_asof 不完全一致：{', '.join(uniq)}；"
                f"本次 holdings 檔名使用最新日期 {uniq[-1]}。"
            )
        return uniq[-1], warnings

    fallback = TODAY.strftime("%Y%m%d")
    warnings.append(
        f"holding_asof 無法解析，本次 holdings 檔名暫用今日日期 {fallback}。"
        "請檢查 SSGA holdings XLSX 格式是否改版。"
    )
    return fallback, warnings


def build_asof_mismatch_warnings(holdings_df, file_meta_asof, file_holding_asof):
    """
    只提示，不中止。
    當 META_ASOF 與 holding_asof 不一致時，meta 與 holdings 會分開存檔。
    """
    warnings = []
    meta_key = normalize_date_input(file_meta_asof)
    holding_key = normalize_date_input(file_holding_asof)

    if meta_key != holding_key:
        warnings.append(
            f"META_ASOF={meta_key} 與 holdings as-of={holding_key} 不一致；"
            f"已先保存 {SNAPSHOT_PREFIX}_meta_{meta_key}.csv，"
            f"holdings 則保存為 {SNAPSHOT_PREFIX}_holdings_{holding_key}.csv。"
        )
        warnings.append(
            f"v3.8 strict 不建立 meta alias；請等 meta/holdings 更新到同一天後再用該日期比較。"
            f"若急著比較，可手動確認內容 as-of 後再自行複製檔案，但不建議自動 alias。"
        )

    if holdings_df is not None and not holdings_df.empty:
        check_cols = ["etf", "holding_asof", "holding_source", "source_url"]
        for c in check_cols:
            if c not in holdings_df.columns:
                holdings_df[c] = ""
        chk = (
            holdings_df[check_cols]
            .drop_duplicates()
            .sort_values(["etf", "holding_asof", "source_url"])
            .reset_index(drop=True)
        )
        for _, r in chk.iterrows():
            hkey = parse_any_date_to_yyyymmdd(r.get("holding_asof", ""))
            if hkey and hkey != meta_key:
                warnings.append(
                    f"{r.get('etf', '')}: holdings_source={r.get('holding_source', '')}，"
                    f"holding_asof={hkey}，目前 META_ASOF={meta_key}。"
                )

    return warnings


def fetch_and_save_snapshot(tickers, output_dir):
    """
    抓取最新 SSGA 資料並保存。
    注意：不讓使用者指定快照日期；檔名日期會自動使用 meta_asof。
    """
    tickers = parse_ticker_list(tickers) if isinstance(tickers, str) else [clean_text(x).upper() for x in tickers]

    holding_parts = []
    meta_parts = []
    errors = []

    for ticker in tickers:
        try:
            hdf = fetch_etf_holdings(ticker, save_raw_dir=output_dir)
            holding_parts.append(hdf)
        except Exception as e:
            errors.append(f"{ticker} holdings 抓取失敗：{e}")

        try:
            mdf = fetch_etf_meta(ticker)
            meta_parts.append(mdf)
        except Exception as e:
            errors.append(f"{ticker} meta 抓取失敗：{e}")

    if not holding_parts:
        raise RuntimeError("全部 ETF holdings 都抓取失敗，無法保存快照。")

    holdings_df = pd.concat(holding_parts, ignore_index=True) if holding_parts else pd.DataFrame()
    meta_df = pd.concat(meta_parts, ignore_index=True) if meta_parts else pd.DataFrame()

    file_meta_asof, date_warnings = resolve_file_meta_asof(meta_df, holdings_df)
    errors.extend(date_warnings)

    # 最小改動新增：
    # meta 與 holdings 各自使用自己的 as-of 日期保存。
    # 這樣 META_ASOF 已更新但 holdings XLSX 尚未更新時，也可以先留下 meta_<META_ASOF>.csv。
    if SAVE_META_AND_HOLDINGS_BY_OWN_ASOF:
        file_holding_asof, holding_warnings = resolve_file_holding_asof(holdings_df)
        errors.extend(holding_warnings)
        errors.extend(build_asof_mismatch_warnings(holdings_df, file_meta_asof, file_holding_asof))
    else:
        file_holding_asof = file_meta_asof

    holdings_file = os.path.join(output_dir, f"{SNAPSHOT_PREFIX}_holdings_{normalize_date_input(file_holding_asof)}.csv")
    meta_file = os.path.join(output_dir, f"{SNAPSHOT_PREFIX}_meta_{normalize_date_input(file_meta_asof)}.csv")

    holdings_df.to_csv(holdings_file, index=False, encoding="utf-8-sig")
    meta_df.to_csv(meta_file, index=False, encoding="utf-8-sig")

    # v3.7 最小改動修正：
    # 不再把 meta_asof=20260708 的內容另存為 meta_20260707.csv。
    # 只有 meta 與所有 holdings 的 as-of 完全同日，才自動填入 Widget 今日快照日期。
    meta_asof_key = normalize_date_input(file_meta_asof)
    holding_asof_key = normalize_date_input(file_holding_asof)

    meta_dates = set()
    if meta_df is not None and not meta_df.empty and "meta_asof" in meta_df.columns:
        meta_dates = set(_collect_date_keys(meta_df["meta_asof"].dropna().tolist()))

    holding_dates = set()
    if holdings_df is not None and not holdings_df.empty and "holding_asof" in holdings_df.columns:
        holding_dates = set(_collect_date_keys(holdings_df["holding_asof"].dropna().tolist()))

    complete_snapshot_asof = ""
    if meta_dates == {meta_asof_key} and holding_dates == {meta_asof_key}:
        complete_snapshot_asof = meta_asof_key
    else:
        errors.append(
            "日期檢查：本次 meta / holdings as-of 尚未完全同日；"
            f"已保存真實檔名 meta_{meta_asof_key}.csv 與 holdings_{holding_asof_key}.csv，"
            "但不建立 meta alias，避免 20260707 檔名內含 20260708 資料。"
        )
        if meta_dates:
            errors.append(f"meta_asof 實際日期集合：{', '.join(sorted(meta_dates))}")
        if holding_dates:
            errors.append(f"holding_asof 實際日期集合：{', '.join(sorted(holding_dates))}")
        errors.append(
            "本次不自動填入今日快照日期；請等各來源 holdings 與 meta 更新到同一天後再產生兩日比較。"
        )

    # 保留選項：若日後真的想建立 alias，必須把 CREATE_COMPARE_META_ALIAS 改 True；
    # 但檔名會加入 explicit alias 字樣，不會覆蓋/冒充正式 meta_<date>.csv。
    if CREATE_COMPARE_META_ALIAS and complete_snapshot_asof == "" and meta_asof_key != holding_asof_key:
        alias_file = os.path.join(
            output_dir,
            f"{SNAPSHOT_PREFIX}_meta_ALIAS_FOR_COMPARE_{holding_asof_key}_FROM_{meta_asof_key}.csv"
        )
        meta_df.to_csv(alias_file, index=False, encoding="utf-8-sig")
        errors.append(f"已另存明確標示的 alias 檔：{alias_file}")

    return holdings_df, meta_df, holdings_file, meta_file, complete_snapshot_asof, errors


def load_snapshot(output_dir, meta_asof):
    meta_asof = normalize_date_input(meta_asof)
    holdings_file, meta_file = meta_asof_file_paths(output_dir, meta_asof)

    missing = []
    if not os.path.exists(holdings_file):
        missing.append(holdings_file)
    if not os.path.exists(meta_file):
        missing.append(meta_file)
    if missing:
        raise FileNotFoundError(
            "找不到 META_ASOF 快照檔：\n" + "\n".join(missing) +
            "\n\n比較日期必須是之前已經保存過的 META_ASOF 檔案。"
            "SSGA daily holdings 通常只提供最新日，不能穩定回抓歷史日。"
        )

    holdings_df = pd.read_csv(holdings_file, encoding="utf-8-sig")
    meta_df = pd.read_csv(meta_file, encoding="utf-8-sig")
    return holdings_df, meta_df, holdings_file, meta_file

# ============================================================
# 6. 比較 ETF 股數變化 + 持股變化
# ============================================================


def _numeric_series(s):
    return s.apply(lambda x: float(to_number(x)) if not pd.isna(to_number(x)) else pd.NA)


def _make_holding_key(row):
    # 優先用 ticker；若 ticker 空白，才用 CUSIP / ISIN / SEDOL / name
    for c in ["ticker", "cusip", "isin", "sedol", "name"]:
        v = clean_text(row.get(c, "")).upper()
        if v and v not in ["NAN", "NONE", "<NA>"]:
            return v
    return "UNKNOWN"


def prepare_holdings_for_compare(df):
    out = df.copy()
    for c in ["etf", "ticker", "name", "cusip", "isin", "sedol", "sector", "industry", "asset_class", "country", "currency"]:
        if c not in out.columns:
            out[c] = ""
        out[c] = out[c].apply(clean_text)

    for c in ["shares_held", "weight_pct", "market_value_usd"]:
        if c not in out.columns:
            out[c] = pd.NA
        out[c] = _numeric_series(out[c])

    out["holding_key"] = out.apply(_make_holding_key, axis=1)

    # 若同一 ETF + holding_key 重複，數值加總，文字取第一個非空
    agg = {
        "ticker": "first",
        "name": "first",
        "cusip": "first",
        "isin": "first",
        "sedol": "first",
        "sector": "first",
        "industry": "first",
        "asset_class": "first",
        "country": "first",
        "currency": "first",
        "shares_held": "sum",
        "weight_pct": "sum",
        "market_value_usd": "sum",
    }
    out = out.groupby(["etf", "holding_key"], as_index=False).agg(agg)
    return out


def compare_meta(today_meta, compare_meta):
    t = today_meta.copy()
    c = compare_meta.copy()

    for df in [t, c]:
        for col in ["nav", "shares_outstanding", "aum_usd", "net_cash_usd"]:
            if col not in df.columns:
                df[col] = pd.NA
            df[col] = _numeric_series(df[col])
        for col in ["etf", "meta_asof", "fund_name", "shares_outstanding_source", "note"]:
            if col not in df.columns:
                df[col] = ""

    keep = ["etf", "meta_asof", "fund_name", "nav", "shares_outstanding", "aum_usd", "net_cash_usd", "shares_outstanding_source", "note"]
    t = t[keep].add_suffix("_today").rename(columns={"etf_today": "etf"})
    c = c[keep].add_suffix("_compare").rename(columns={"etf_compare": "etf"})

    m = c.merge(t, on="etf", how="outer")

    def delta(col):
        m[f"delta_{col}"] = m[f"{col}_today"] - m[f"{col}_compare"]
        m[f"delta_{col}_pct"] = m.apply(
            lambda r: (r[f"delta_{col}"] / r[f"{col}_compare"] * 100)
            if not pd.isna(r[f"{col}_compare"]) and float(r[f"{col}_compare"]) != 0 else pd.NA,
            axis=1,
        )

    for col in ["nav", "shares_outstanding", "aum_usd", "net_cash_usd"]:
        delta(col)

    out_cols = [
        "etf",
        "meta_asof_compare", "meta_asof_today",
        "fund_name_today",
        "shares_outstanding_compare", "shares_outstanding_today", "delta_shares_outstanding", "delta_shares_outstanding_pct",
        "nav_compare", "nav_today", "delta_nav", "delta_nav_pct",
        "aum_usd_compare", "aum_usd_today", "delta_aum_usd", "delta_aum_usd_pct",
        "net_cash_usd_compare", "net_cash_usd_today", "delta_net_cash_usd", "delta_net_cash_usd_pct",
        "shares_outstanding_source_compare", "shares_outstanding_source_today",
        "note_compare", "note_today",
    ]
    for col in out_cols:
        if col not in m.columns:
            m[col] = pd.NA
    return m[out_cols].sort_values("etf").reset_index(drop=True)


def compare_holdings(today_holdings, compare_holdings):
    t = prepare_holdings_for_compare(today_holdings)
    c = prepare_holdings_for_compare(compare_holdings)

    t["exists_today"] = 1
    c["exists_compare"] = 1

    t = t.add_suffix("_today").rename(columns={"etf_today": "etf", "holding_key_today": "holding_key"})
    c = c.add_suffix("_compare").rename(columns={"etf_compare": "etf", "holding_key_compare": "holding_key"})

    m = c.merge(t, on=["etf", "holding_key"], how="outer")

    for col in ["ticker", "name", "cusip", "isin", "sedol", "sector", "industry", "asset_class", "country", "currency"]:
        m[col] = m.get(f"{col}_today", pd.Series(index=m.index, dtype="object")).fillna("")
        if f"{col}_compare" in m.columns:
            m[col] = m[col].replace("", pd.NA).fillna(m[f"{col}_compare"]).fillna("")

    for col in ["shares_held", "weight_pct", "market_value_usd"]:
        for side in ["today", "compare"]:
            full = f"{col}_{side}"
            if full not in m.columns:
                m[full] = pd.NA
            m[full] = _numeric_series(m[full])

        m[f"delta_{col}"] = m[f"{col}_today"] - m[f"{col}_compare"]
        m[f"delta_{col}_pct"] = m.apply(
            lambda r: (r[f"delta_{col}"] / r[f"{col}_compare"] * 100)
            if not pd.isna(r[f"{col}_compare"]) and float(r[f"{col}_compare"]) != 0 else pd.NA,
            axis=1,
        )

    m["exists_today"] = m.get("exists_today_today", pd.Series(index=m.index)).fillna(0).astype(int)
    m["exists_compare"] = m.get("exists_compare_compare", pd.Series(index=m.index)).fillna(0).astype(int)

    def status(row):
        if row["exists_compare"] == 0 and row["exists_today"] == 1:
            return "新增持股"
        if row["exists_compare"] == 1 and row["exists_today"] == 0:
            return "移除持股"
        ds = row.get("delta_shares_held", pd.NA)
        dw = row.get("delta_weight_pct", pd.NA)
        if not pd.isna(ds) and ds > 0:
            return "股數增加"
        if not pd.isna(ds) and ds < 0:
            return "股數減少"
        if not pd.isna(dw) and abs(dw) > 1e-10:
            return "權重變化"
        return "無明顯變化"

    m["change_status"] = m.apply(status, axis=1)

    out_cols = [
        "etf", "change_status", "holding_key", "ticker", "name",
        "shares_held_compare", "shares_held_today", "delta_shares_held", "delta_shares_held_pct",
        "sector", "industry", "asset_class", "country", "currency", "cusip", "isin", "sedol",
        "weight_pct_compare", "weight_pct_today", "delta_weight_pct",
        "market_value_usd_compare", "market_value_usd_today", "delta_market_value_usd", "delta_market_value_usd_pct",
        "exists_compare", "exists_today",
    ]
    for col in out_cols:
        if col not in m.columns:
            m[col] = pd.NA

    # 先列變動，再依 ETF 與股數變化絕對值排序
    m["abs_delta_shares_held"] = m["delta_shares_held"].abs()
    m["abs_delta_weight_pct"] = m["delta_weight_pct"].abs()
    out = m[out_cols + ["abs_delta_shares_held", "abs_delta_weight_pct"]].copy()
    out = out.sort_values(["etf", "change_status", "abs_delta_shares_held", "abs_delta_weight_pct"], ascending=[True, True, False, False])
    return out.reset_index(drop=True)


def build_holdings_summary(detail):
    df = detail.copy()

    def count_status(x, st):
        return int((x == st).sum())

    rows = []
    for etf, g in df.groupby("etf"):
        row = {
            "etf": etf,
            "持股數_compare": int((g["exists_compare"] == 1).sum()),
            "持股數_today": int((g["exists_today"] == 1).sum()),
            "新增持股數": count_status(g["change_status"], "新增持股"),
            "移除持股數": count_status(g["change_status"], "移除持股"),
            "股數增加檔數": count_status(g["change_status"], "股數增加"),
            "股數減少檔數": count_status(g["change_status"], "股數減少"),
            "權重變化但股數不變檔數": count_status(g["change_status"], "權重變化"),
            "無明顯變化檔數": count_status(g["change_status"], "無明顯變化"),
            "總權重_compare(%)": g["weight_pct_compare"].sum(skipna=True),
            "總權重_today(%)": g["weight_pct_today"].sum(skipna=True),
            "總權重變化(pp)": g["delta_weight_pct"].sum(skipna=True),
            "總市值_compare(USD)": g["market_value_usd_compare"].sum(skipna=True),
            "總市值_today(USD)": g["market_value_usd_today"].sum(skipna=True),
            "總市值變化(USD)": g["delta_market_value_usd"].sum(skipna=True),
        }
        rows.append(row)

    return pd.DataFrame(rows).sort_values("etf").reset_index(drop=True)

# ============================================================
# 7. Excel 報告輸出
# ============================================================


def safe_sheet_name(name):
    return re.sub(r"[\[\]\:\*\?\/\\]", "_", name)[:31]


def apply_excel_style(ws):
    header_fill = PatternFill("solid", fgColor="D9EAF7")
    active_etf_fill = PatternFill("solid", fgColor=ACTIVE_ETF_ROW_FILL_COLOR)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    # v3.8.10：只要工作表含 etf 欄位，指定主動 ETF 的整列套用淺黃色。
    headers = [clean_text(cell.value).lower() for cell in ws[1]]
    if "etf" in headers:
        etf_col_idx = headers.index("etf") + 1
        for row_idx in range(2, ws.max_row + 1):
            etf = clean_text(ws.cell(row=row_idx, column=etf_col_idx).value).upper()
            if etf in ACTIVE_ETF_TICKERS:
                for col_idx in range(1, ws.max_column + 1):
                    ws.cell(row=row_idx, column=col_idx).fill = active_etf_fill

    # 自動欄寬
    for col_idx, col_cells in enumerate(ws.columns, start=1):
        max_len = 0
        for cell in col_cells[:200]:
            v = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(v))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 2, 10), 40)

    # delta / change 欄位：正紅負綠
    headers = [cell.value for cell in ws[1]]
    color_keywords = ["delta", "變化", "增加", "減少"]
    for col_idx, h in enumerate(headers, start=1):
        hstr = clean_text(h).lower()
        if not any(k.lower() in hstr for k in color_keywords):
            continue
        for row_idx in range(2, ws.max_row + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            v = to_number(cell.value)
            if pd.isna(v):
                continue
            if float(v) > 0:
                cell.font = Font(color="FF0000")
            elif float(v) < 0:
                cell.font = Font(color="008000")


def export_compare_report(output_dir, today_date, compare_date, meta_cmp, leveraged_cmp, holdings_summary, holdings_detail, today_meta, compare_meta):
    today_date = normalize_date_input(today_date)
    compare_date = normalize_date_input(compare_date)
    out_file = os.path.join(output_dir, f"{SNAPSHOT_PREFIX}_compare_report_{today_date}_vs_{compare_date}.xlsx")

    added = holdings_detail[holdings_detail["change_status"] == "新增持股"].copy()
    removed = holdings_detail[holdings_detail["change_status"] == "移除持股"].copy()
    inc = holdings_detail[holdings_detail["delta_shares_held"] > 0].sort_values(["etf", "delta_shares_held"], ascending=[True, False]).copy()
    dec = holdings_detail[holdings_detail["delta_shares_held"] < 0].sort_values(["etf", "delta_shares_held"], ascending=[True, True]).copy()
    weight_chg = holdings_detail[holdings_detail["delta_weight_pct"].abs() > 0].sort_values(["etf", "abs_delta_weight_pct"], ascending=[True, False]).copy()

    sheets = {
        "ETF股數變化": meta_cmp,
        "槓桿ETF": leveraged_cmp,
        "持股變化摘要": holdings_summary,
        "持股變化明細": holdings_detail,
        "新增持股": added,
        "移除持股": removed,
        "股數增加Top": inc.groupby("etf", group_keys=False).head(30) if not inc.empty else inc,
        "股數減少Top": dec.groupby("etf", group_keys=False).head(30) if not dec.empty else dec,
        "權重變化Top": weight_chg.groupby("etf", group_keys=False).head(30) if not weight_chg.empty else weight_chg,
        "today_meta_raw": today_meta,
        "compare_meta_raw": compare_meta,
    }

    with pd.ExcelWriter(out_file, engine="openpyxl") as writer:
        for sheet, df in sheets.items():
            df.to_excel(writer, sheet_name=safe_sheet_name(sheet), index=False)
            apply_excel_style(writer.sheets[safe_sheet_name(sheet)])

    return out_file


def run_compare(output_dir, today_date, compare_date):
    today_holdings, today_meta, today_hfile, today_mfile = load_snapshot(output_dir, today_date)
    compare_holdings_df, compare_meta_df, comp_hfile, comp_mfile = load_snapshot(output_dir, compare_date)

    meta_cmp = compare_meta(today_meta, compare_meta_df)
    detail = compare_holdings(today_holdings, compare_holdings_df)
    summary = build_holdings_summary(detail)

    leveraged_today_file = ""
    leveraged_compare_file = ""
    leveraged_parts = []

    try:
        leveraged_today_df, leveraged_today_file = load_combined_leveraged_snapshot(output_dir, today_date)
        leveraged_compare_df, leveraged_compare_file = load_combined_leveraged_snapshot(output_dir, compare_date)

        for df in [leveraged_today_df, leveraged_compare_df]:
            if "issuer" not in df.columns:
                df["issuer"] = ""
            df["issuer"] = df["issuer"].fillna("").apply(clean_text)

        issuer_order = ["TradR", "Direxion", "Roundhill", "REX/T-REX", "GraniteShares"]
        all_issuers = []
        for issuer in issuer_order + sorted(set(leveraged_today_df["issuer"]) | set(leveraged_compare_df["issuer"])):
            issuer = clean_text(issuer)
            if issuer and issuer not in all_issuers:
                all_issuers.append(issuer)

        for issuer in all_issuers:
            today_part = leveraged_today_df[leveraged_today_df["issuer"] == issuer].copy()
            compare_part = leveraged_compare_df[leveraged_compare_df["issuer"] == issuer].copy()
            leveraged_parts.append(compare_tradr_meta(today_part, compare_part))

    except Exception as e:
        leveraged_parts.append(pd.DataFrame([{
            "etf": "",
            "issuer_today": "TradR + Direxion + Roundhill + REX/T-REX + GraniteShares",
            "note_today": str(e),
            "Premium/Discount": pd.NA,
        }]))

    tradr_cmp = pd.concat(leveraged_parts, ignore_index=True, sort=False)
    if "issuer_today" in tradr_cmp.columns and "etf" in tradr_cmp.columns:
        tradr_cmp = tradr_cmp.sort_values(["issuer_today", "etf"], na_position="last").reset_index(drop=True)

    report_file = export_compare_report(
        output_dir=output_dir,
        today_date=today_date,
        compare_date=compare_date,
        meta_cmp=meta_cmp,
        leveraged_cmp=tradr_cmp,
        holdings_summary=summary,
        holdings_detail=detail,
        today_meta=today_meta,
        compare_meta=compare_meta_df,
    )

    return {
        "today_holdings_file": today_hfile,
        "today_meta_file": today_mfile,
        "compare_holdings_file": comp_hfile,
        "compare_meta_file": comp_mfile,
        "leveraged_today_file": leveraged_today_file,
        "leveraged_compare_file": leveraged_compare_file,
        "report_file": report_file,
        "meta_cmp": meta_cmp,
        "tradr_cmp": tradr_cmp,
        "holdings_summary": summary,
        "holdings_detail": detail,
    }


# ============================================================
# 7B. v3 輸出檢查：快速抓常見欄位 / 日期 / 權重問題
# ============================================================

def build_snapshot_quality_checks(holdings_df, meta_df):
    """
    回傳本次快照的檢查表。
    主要檢查：
    1) DISK / LAZR 是否成功解析 "% of Net Assets" 到 weight_pct。
    2) 各 ETF 權重是否全空。
    3) 各 ETF 權重加總是否明顯異常。
    4) holdings_asof / meta_asof 是否不同。
    """
    rows = []

    h = holdings_df.copy() if holdings_df is not None else pd.DataFrame()
    m = meta_df.copy() if meta_df is not None else pd.DataFrame()

    if h.empty:
        return pd.DataFrame([{
            "check_item": "holdings_rows",
            "etf": "",
            "status": "FAIL",
            "message": "holdings_df 為空，無法產生持股變化報告。",
        }])

    for col in ["etf", "holding_asof", "holding_source", "weight_pct", "shares_held", "market_value_usd", "raw_columns"]:
        if col not in h.columns:
            h[col] = pd.NA

    if not m.empty:
        for col in ["etf", "meta_asof", "nav", "shares_outstanding", "aum_usd", "shares_outstanding_source"]:
            if col not in m.columns:
                m[col] = pd.NA

    for etf, g in h.groupby("etf"):
        wt = _numeric_series(g["weight_pct"])
        wt_nonnull = int(wt.notna().sum())
        wt_sum = wt.sum(skipna=True)
        source_name = clean_text(g["holding_source"].dropna().astype(str).iloc[0]) if g["holding_source"].notna().any() else ""
        holding_asof = clean_text(g["holding_asof"].dropna().astype(str).iloc[0]) if g["holding_asof"].notna().any() else ""
        meta_asof = ""
        shares_src = ""
        if not m.empty and "etf" in m.columns:
            mg = m[m["etf"].astype(str).str.upper() == str(etf).upper()]
            if not mg.empty:
                meta_asof = clean_text(mg.iloc[0].get("meta_asof", ""))
                shares_src = clean_text(mg.iloc[0].get("shares_outstanding_source", ""))

        if wt_nonnull == 0:
            rows.append({
                "check_item": "weight_pct",
                "etf": etf,
                "status": "FAIL",
                "message": "weight_pct 全部為空；請檢查來源欄位是否為 % of Net Assets / Weight (%) / Weight。",
            })
        else:
            rows.append({
                "check_item": "weight_pct",
                "etf": etf,
                "status": "OK",
                "message": f"已解析 {wt_nonnull} 筆 weight_pct；權重合計約 {float(wt_sum):.4f}%。",
            })

        # 完整 holdings 通常接近 100%；若是 page top10 fallback，低於 100% 是合理的。
        if wt_nonnull > 0 and "fallback" not in source_name.lower():
            if float(wt_sum) < 80 or float(wt_sum) > 120:
                rows.append({
                    "check_item": "weight_sum",
                    "etf": etf,
                    "status": "WARN",
                    "message": f"權重合計 {float(wt_sum):.4f}% 偏離 100%；請確認來源欄位與是否含現金/其他資產。",
                })
            else:
                rows.append({
                    "check_item": "weight_sum",
                    "etf": etf,
                    "status": "OK",
                    "message": f"權重合計 {float(wt_sum):.4f}%。",
                })

        if meta_asof and holding_asof:
            hkey = parse_any_date_to_yyyymmdd(holding_asof)
            mkey = parse_any_date_to_yyyymmdd(meta_asof)
            if hkey and mkey and hkey != mkey:
                rows.append({
                    "check_item": "asof_mismatch",
                    "etf": etf,
                    "status": "INFO",
                    "message": f"meta_asof={mkey}、holding_asof={hkey} 不同；程式已保存 meta alias 供比較。",
                })

        if str(etf).upper() in ["DISK", "LAZR"] and shares_src == "not_available_on_tema_page":
            rows.append({
                "check_item": "shares_outstanding",
                "etf": etf,
                "status": "INFO",
                "message": "Tema 頁面目前未穩定提供 Shares Outstanding；ETF 股數變化可能留空，但持股權重變化可比較。",
            })

        if str(etf).upper() == "SMH" and shares_src in ["not_available_on_vaneck_page", "derived_aum_div_nav"]:
            rows.append({
                "check_item": "shares_outstanding",
                "etf": etf,
                "status": "INFO",
                "message": "VanEck 頁面若未直接提供 Shares Outstanding，程式會優先用 Total Net Assets / NAV 反推；若無法反推則留空。",
            })

    return pd.DataFrame(rows)


def holdings_preview_by_etf(holdings_df, n=8):
    """每檔 ETF 顯示前 n 筆，避免預覽只看到 XLK、看不到 DISK / LAZR。"""
    if holdings_df is None or holdings_df.empty:
        return pd.DataFrame()
    show_cols = [
        c for c in [
            "etf", "holding_asof", "roundhill_official_holding_asof", "roundhill_source_filename_date", "roundhill_holdings_filename_date", "roundhill_http_last_modified_et", "roundhill_http_last_modified_weekend", "roundhill_weekend_mapped_to_friday",
            "ticker", "name", "shares_held", "weight_pct",
            "market_value_usd", "holding_source", "raw_columns"
        ]
        if c in holdings_df.columns
    ]
    tmp = holdings_df[show_cols].copy()
    if "weight_pct" in tmp.columns:
        tmp["_sort_weight"] = _numeric_series(tmp["weight_pct"])
        tmp = tmp.sort_values(["etf", "_sort_weight"], ascending=[True, False])
        tmp = tmp.drop(columns=["_sort_weight"])
    else:
        tmp = tmp.sort_values(["etf"])
    return tmp.groupby("etf", group_keys=False).head(n).reset_index(drop=True)


# ============================================================
