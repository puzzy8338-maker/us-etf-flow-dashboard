# US ETF Flow — GitHub Pages v3.8.58-pages.3

原始 Colab v3.8.58 移植版。無需 Google Drive 憑證、Colab 或外部前端 CDN。
網站為靜態 HTML + CSS + JS，比較在瀏覽器執行；Python 抓取在 GitHub Actions runner 執行。

## v3.8.58-pages.3 — 新增資安 ETF

預設 ETF 清單由 44 檔增為 47 檔，加入 CIBR、HACK、BUG，並沿用台灣時間四次更新。三檔都是一般 ETF，會一併出現在 ETF 股數變化與持股比較，不放在槓桿 ETF 分頁。

| ETF | 發行商 | Holdings | Meta |
|---|---|---|---|
| CIBR | First Trust | 官網完整持股表（含日期、股數、權重） | 官方 Current Fund Data：Closing NAV、Total Net Assets、Outstanding Shares |
| HACK | Amplify ETFs | 官網下載 Widget 公開的日期化 Firestore holdings 文件 | 同日期 Firestore daily 文件；失敗用官網 Fund Details / NAV 表 |
| BUG | Global X | 官方 dated CSV；如 CSV 失敗，驗證官方巴西區域頁是完整持股表才採用 | 美國官網 Fund Details / ETF Prices；若美國站 429，官方區域頁提供 NAV 與四捨五入的 AUM，Shares Outstanding 保持空白，不推算 |

- 核對 holdings 的日期、必要股數欄位、筆數、總權重接近 100%，拒絕 Top 10 不完整結果、文件日期錯位與未來日期。
- 只在後續擷取成功後加入每日快照；未追溯補造三檔的歷史資料。
- 股數未公布時仍保留當日其他有效欄位，並記錄在 last-run.json；下一排程再次嘗試。
- scripts/cybersecurity.py 為獨立發行商 adapter。執行 python tests/test_cybersecurity.py 做離線解析測試。
- 實際來源驗證：CIBR 47 筆持股（含其他／現金）、HACK 27 筆、BUG 37 筆（含其他／現金），總權重接近 100%；CIBR/HACK Meta 已驗證、BUG 區域頁 Meta 已驗證。BUG 美國官網 HTTP 429，該站完整 Meta 的實際連線仍需在 GitHub runner 驗證。
- 注意：Global X 官方 CSV 附有資料使用、再散布限制聲明。若 repo / GitHub Pages 是 public，發布前需自行確認發行商資料授權及使用條款。此專案包未加入新擷取的三檔官方原始快照。

## State Street XL 產業 ETF 更新優先順序

適用全部 11 檔：XLB、XLC、XLE、XLF、XLI、XLK、XLP、XLRE、XLU、XLV、XLY。

1. 優先下載 State Street 官方 `navhist-us-en-{ticker}.xlsx`（NAV History），依文件日期取得完整 NAV、Shares Outstanding、Total Net Assets，取最近已收盤 NYSE 交易日；指定回補日期時直接找該日，不以別日代替。
2. 再獨立下載官方 `holdings-daily-us-en-{ticker}.xlsx`（Daily Holdings）。持股未更新時保留其真實日期及既有歷史；不將持股或基金數據重新標成另一日。
3. 官網基金頁僅補充獨立標示同日的 Net Cash Amount；NAV History 失敗或無有效日期列時，才採用有確切日期與完整三欄的基金頁數據（可能四捨五入，不反推流通股數）。
4. 同一日期封存時，精確 NAV History 優先於基金頁，避免後續更新將精確股數改回近似值。兩類資料可分別更新；非 XL ETF 來源與排程不變。

## Tema 官網新版（DISK、LAZR、NASA、VOLT）

- 從官方 `Fund Snapshot` 的獨立日期與欄位讀取 NAV、AUM、直接公布的流通股數。
- 持股由新版 `Holdings` 區段取得全量持股筆數、日期及帶日期的 CSV/XLSX 官網連結。CSV 優先；不使用舊無日期下載連結或 Top 10 取代全量。核對下載連結、文件及官網日期、筆數和權重總計。
- 新 CSV 保留完整 ticker（含前導零、海外市場尾碼及 SPV）、股數、權重、市值。比較舊無 ticker 的 Tema 歷史資料時，優先核對 CUSIP；無 CUSIP 時以唯一名稱對應的 ticker 匹配，避免新版格式造成假新增／移除。其他發行商比較鍵不變。

## 初次部署（重要）

1. 建立新的 GitHub repository（建議 `us-etf-flow-dashboard`、`main` 分支）。免費 GitHub Pages 通常需要 public repository。上傳前確認你願意將 ETF 原始資料公開；若不願公開，請使用支援私有存放庫的 GitHub 方案或保持本機使用。
2. 解壓 ZIP，將**專案內所有檔案及資料夾**（含隱藏的 `.github/`）提交到 repo 根目錄。不需要將 ZIP 本身提交。
3. Settings → Pages → Build and deployment → Source 選 **GitHub Actions**（不是 Deploy from a branch）。
4. Actions → Deploy ETF dashboard → Run workflow → main。完成後可由 Settings → Pages 查看網址，例如 `https://<username>.github.io/us-etf-flow-dashboard/`。
5. Settings → Actions → General → Workflow permissions：如果組織規則允許，選 Read and write permissions，讓更新工作可提交資料。不要新增 PAT 或 Drive secret。
6. Actions → Update ETF snapshots → Run workflow，可手動測第一次抓取。預設台灣時間週二至週六 **08:30、18:30、22:00、23:30** 四次擷取；UTC 分別為 00:30、10:30、14:00、15:30。每次完成後提交並部署已取得的資料，不必等待全部來源同日更新；節假日不編造資料。若來源未更新，後續排程會再次嘗試，也可手動重跑。GitHub Actions 排程可能延遲，且同一抓取工作不並行，因此前次未完成時後次會等待。

部署工作分開以 `workflow_run` 監聽更新完成。因 `GITHUB_TOKEN` 自動 commit 不會觸發一般 Pages branch 更新，此方式可在每日更新後部署最新 main 內容。若遇 configure-pages "Get Pages site failed / Not Found"，先確認第 3 步已完成。

Git CLI 例：
```bash
git init -b main
git add .
git commit -m "Import ETF Flow v3.8.58 and historical snapshots"
git remote add origin https://github.com/YOUR_ACCOUNT/us-etf-flow-dashboard.git
git push -u origin main
```

## 歷史備份（已實際遷移）

原 Drive 報表所在資料夾共 490 份項目；其中全部 363 份原始每日快照 CSV，已無損轉成各自的 `.csv.gz`，解壓後與 Drive 所下載的 CSV 逐位元組相同，並留存 SHA-256。
- 126 holdings（含舊檔名 3）
- 128 meta（含舊檔名 3）
- 109 leveraged meta
- 歷史日期：2026-06-25 ～ 2026-12-23；128 不同日期、126 組 holdings + meta 配對、2 個日期缺 holdings（20260907、20261126）。沒有自行補造。
- 4 組日期所有 meta/holdings ETF 均有日期且完全同日；其他有不同日或有空白日期，網站會提醒。原始日期、欄位和缺值皆保留。
- 125 份可由快照重新計算的舊 Excel 比較報告未全量複製，保留指定連結的 Excel，以及 LITX / AAOX 兩份特別的歷史 AUM 試算表於 `reference/`（不發布到網站）。參數、取得時間與日內資料更新可能使重新計算的報表不完全等同歷史 Excel。
- `reference/history_manifest.json` 為原始 CSV 名稱、大小與 SHA-256。網站只發布 docs/。

## 使用方式

開啟網頁自動選擇今日快照日期 **最新資料**，比較日預設為最近一次已驗證資料的前一個有效交易日，並自動比較。也可手動選擇指定今日日期：
- 一般 ETF 依目前預設 ETF 清單，槓桿 ETF 依歷史發行商＋代號群組，各自取最近一個已收盤 NYSE 交易日且檔案與實際日期一致的完整群組。meta、holdings、leveraged 獨立取最近日期；不拼接不同日的持股或補造個別欄位。
- 比較日也依 ETF 及資料類型選擇所選日期當天或之前最近有效整組資料（指定今日日期時也適用）。實際歸檔日期保留；若今日資料與實際比較資料同日、較早，或沒有可用歷史資料，不計算變動、不把所有持股誤判為新增／移除。單一欄位缺值不與其他日期拼接。
- Pages 部署自動由現有歸檔產生含各 ETF 有效歷史日期清單的 `latest.json` 與三個 `latest_*.csv.gz`，瀏覽器只下載所需比較日檔案；不另外向官網擷取、不改寫逐日檔案。指定日期模式的今日快照仍嚴格依指定日期驗證。最新資料狀態、比較狀態與來源日期放在表格最右側。
- 本機靜態網站可先安裝 `exchange-calendars`，執行 `python scripts/latest_snapshot.py` 建置最新資料檔。

包含 ETF 股數變化、槓桿 ETF、持股變化摘要及明細、新增/移除、增減股數 Top30、權重變化 Top30。
可搜尋、篩選 ETF、欄位排序、捲軸瀏覽、匯出篩選後 CSV 及包含 11 分頁的 XLSX（含原始 meta）。
主動 ETF 淺黃色標註、增加紅色及減少綠色。NAV/AUM/折溢價使用原始資料欄位。若比較日 ETF 清單不同或某 ETF 整檔缺漏，該 ETF 暫不做持股新增/移除比較，避免誤判清倉；資料內日期不一致或缺日期仍會提示。
日期選單顯示缺少 meta、holdings 或 leveraged 的日期；未取得的類型顯示暫無，不影響其他可比較類型。網頁按 gzip SHA-256 讀取更新版本，避免同日快照被舊快取卡住。日期警告顯示不一致或缺日期，不自動把 meta 日期改成 holdings 日期、不產生假 alias。
瀏覽器數值處理直接轉換科學記號，避免原程式的正規表示式把很小的數值（例如 1e-5）變成無效值；這可能使少量權重差異與舊版 Python Excel 不同。持股重複列數值加總沿用原程式。

## 專案架構

- `.github/workflows/update.yml`：抓取、品質檢查、歷史壓縮、提交。
- `.github/workflows/pages.yml`：發布 docs/，不要求 Google Drive 掛載。
- `scripts/collector.py`：原 3.8.58 的資料來源、ETF 清單、日期判定及報表函式，移除 Colab Widget 與啟動時自動 pip。
- `scripts/cybersecurity.py`：CIBR、HACK、BUG 官方來源獨立擷取與日期驗證。
- `scripts/update.py`：每日批次抓取，保留原合併槓桿快照流程。
- `scripts/archive.py`：匯入 CSV、Gzip 無損封存、SHA256、日期索引、以 ETF（槓桿 ETF 加發行商）為單位合併同日期多次擷取結果，保留較完整的已驗證同日資料，不讓另一個 ETF 抓取失敗阻擋本次成功內容更新（保守策略；若資料官方修正造成筆數降低，可手動檢查後替換）。
- `scripts/report.py`：從已備份原始 CSV 使用原 Python 邏輯匯出 Excel（離線，不需抓取）。
- `docs/data/index.json`：日期清單、實際可配對日期、各檔筆數、來源日期與 SHA-256。
- `docs/data/*.csv.gz`：逐日、逐類型壓縮快照，原始資料未改名（舊版檔名仍保留）。
- `docs/compare.js`：瀏覽器比較邏輯。
- `docs/xlsx.js`：本機 XLSX 產生，不使用 CDN。
- `tests/test_compare.cjs`：真實兩日資料與 Excel 產出測試。
- `tests/test_partial.py`：四次更新所需的逐 ETF 合併、缺漏保護與日期配對測試。

## 本機使用 / 匯入

```bash
python -m http.server 8000 --directory docs
# 網址 http://localhost:8000
node tests/test_compare.cjs
python tests/test_partial.py
python tests/test_cybersecurity.py
# 安裝依賴後，可以手動抓取或原版 Excel 報告：
pip install -r requirements.txt
python -m playwright install --with-deps chromium
python scripts/update.py
python scripts/report.py 20261223 20261222 --output reports
# 匯入其他 Drive 下載的 CSV（無損；同名不同內容預設拒絕）
python scripts/archive.py --import-dir /path/to/old/snapshots
```

注意：Chrome/Edge 等現代瀏覽器須支援 DecompressionStream。發行商官網對 GitHub runner 的 403/429 / 渲染載入時間可能與 Colab 不同，原本 fallback 及重試規則保留，但尚未實際在新 GitHub repo 的 runner 進行抓取試跑。大型槓桿清單及 Playwright 可能需較久，workflow timeout 180 分鐘；可看 Actions log 與 `docs/data/last-run.json`。不建議把所有抓取原始 HTML、Excel 快照報表或暫存檔提交到 repo。

## iShares IY? / IX?（美國上市三碼系列）

依 [iShares 官方基金清單](https://www.ishares.com/us/products/etf-investments) 納入 18 檔：IYC、IYE、IYF、IYG、IYH、IYJ、IYK、IYM、IYR、IYT、IYW、IYY、IYZ、IXC、IXG、IXJ、IXN、IXP。原先 IYW、IYE、IXC 已在預設清單；IXN 只有來源設定，其餘一併加入。一般 ETF 預設 47 → 62 檔（非槓桿 ETF）。

- 官方 Historical 工作表回補獨立日期的 NAV 與直接公布的 Shares Outstanding；最新資料優先使用分別驗證日期相同的官方 Fund Facts 及 NAV API。歷史 AUM 如沒有同日官方 Net Assets，使用 NAV × 股數估算並明確標示，不反推流通股數。
- 官方新版 `holdings.all` 日期化 API 保留 Ticker、ISIN、CUSIP、SEDOL、Quantity、Weight、Market Value；核對產品 ID、實際日期、完整陣列、股數與總權重約 100%。若要求 12/30 但回應 12/29，不會標成 12/30。全球 ETF 的同代號不同證券依 ISIN 等識別碼分開。
- 一般更新維持原排程；當較晚 session 已有官方資料時，僅補抓最近三個交易日內跳過的 IY/IX 歷史日期。既有其他 ETF 的發行商及封存方式不變。
- 2026/12/01–12/30 NAV／流通股數 378 組（18 檔 × 21 個已完成交易日），2026/12/01–12/29 holdings 360 組（18 檔 × 20 日）。在台灣 12/31 上午回補時，12/30 的持股尚未發布；維持真實日期，之後排程補抓。報告見 `docs/data/ishares_iy_ix_backfill_20261201_20261230.json`。
- 手動 workflow 可填 `ishares_history_start`、`ishares_history_end`（YYYYMMDD）只回補 18 檔。或使用 `python scripts/backfill_ishares.py --start 20261201 --end 20261230`。
- 僅保存圖表所需標準化數值資料，不上傳官網原始 Excel 或 JSON；若 repo 為 public，仍須確認 iShares／BlackRock 資料使用及公開再散布授權。

### GLD / XBI / BOTZ / PPA (December 2026)
- GLD and XBI: dated State Street NAV History workbook supplies exact NAV, shares outstanding and AUM. XBI daily holdings workbook is captured only under its printed portfolio date.
- GLD is a physical gold trust. Its aggregate gold quantity is recorded in **troy ounces**, explicitly named `Physical gold (troy oz; not shares)`; it is not a constituent stock or the ETF's outstanding shares. The gold archive and gold-price series are not copied into the repository.
- BOTZ: official date-specific Global X holding files, identity/date/full-weight validation; official US fund page supplies shares outstanding. If rate-limited, the regional page provides independently dated rounded NAV/AUM only; shares stay missing, never inferred.
- PPA: official Invesco price/holdings JSON; holdings use effectiveBusinessDate (not publication date). Historical NAV series is archived with missing shares/AUM left blank when the issuer does not provide dated values. The latest holdings endpoint does not return requested historical holdings.
- `python scripts/backfill_four_etfs.py --start 20261201 --end 20261231` repeats the verified history process; regular updates also retry up to two recent missing dates for supported historical sources.
- Only normalized factual metrics/holdings are archived, not source XLSX/CSV/JSON documents, graphics or licensed gold-price benchmarks. Official holding/GLD archive downloads contain redistribution restrictions; confirm applicable permissions for public reuse.

### Phase 1 all-ETF history and licensed fallback (2026-06-25 onward)

- One-time **Backfill ETF phase 1 archive** workflow: every configured normal
  ETF, exact completed sessions 2026-06-25 through 2026-12-31 (inclusive);
  missing official NAV, shares outstanding, and full holdings only. It tries
  iShares historical workbooks and dated holdings, State Street NAV History,
  Global X dated holdings/trading history, the GLD gold archive, Invesco NAV,
  and dated shared Roundhill files where supported. It does not claim that
  every issuer offers complete historical holdings. Rerun manually to continue.
  The archive report is `docs/data/phase1-coverage.json`.
- Daily official issuer collection stays first. Optional fallback scans only
  the five most recent completed US sessions on/after 2026-06-25. A manual
  recollect uses its exact requested date on/after that start. No earlier
  archive is touched by the new backup layer. All existing archive rows are
  retained; dated official fields supersede backup fields.
- Third-party APIs require provider credentials even for recent historical
  dates. Public-repository redistribution is separate from API access.
  By default **none** is called. In Settings → Secrets and variables → Actions,
  configure **only providers whose license permits publishing these data**.
  Variable `ETF_BACKUP_PUBLIC_PROVIDERS` is a comma-separated allowlist:
  `equibles,factset,ortex,sparcero`. Repository secrets: `EQUIBLES_API_KEY`,
  `ORTEX_API_KEY`, `SPARCERO_API_KEY`; FactSet requires a licensed normalized
  HTTPS feed (secrets `FACTSET_ETF_FEED_URL`, `FACTSET_ETF_FEED_TOKEN`).
  FactSet commercial dataset packages do not expose a universal ETF endpoint;
  the feed must return exact-date fund identity and reported fields under the
  subscription. JSON contract for meta: `{ticker,verified:true,complete:true,
  data:[{date,currency:"USD",nav,aum_usd,shares_outstanding,reportedFields:[...]}]}`;
  holdings: `{ticker,verified:true,complete:true,date,currency:"USD",
  coverage:"full",count,data:[{name,ticker,isin,shares,weight,value}]}`
  (weight in percent, value USD). HTTPS only, no redirects. For Sparcero,
  variable `ETF_BACKUP_ISIN_MAP` contains a JSON map of issuer-verified
  ticker-to-ISIN mappings. Do not publish credentials or raw vendor payloads.
- Rate caps per run: 12 Equibles calls, 8 ORTEX calls, 1 FactSet and 1 Sparcero
  call; no retry on auth failure, rate limiting or payment-required errors.
  These are call caps, not a guarantee of free usage. Missing or unproven
  data remains blank; no top-10 holdings, no last-date copies and no inferred
  vendor share counts. Paginated/incomplete responses are rejected.
