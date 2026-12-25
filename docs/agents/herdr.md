# 多 harness 協作規範（herdr、任務經理、模型路由）

目的：多個 agent 同時工作時，開發與管理工作都在看得見的 herdr pane 前景執行，使用者與主控隨時知道誰在做什麼、做到哪。

主控對使用者的行為規範見 [controller-conduct.md](controller-conduct.md)，效力優先於本檔。

## 開工檢查清單

- 確認 `HERDR_ENV=1`；pane 一律以當下查得的動態 ID 或 agent 名稱指定，嚴禁寫死（第 1 節）
- 送進其他 pane 的文字以 `[herdr:<來源>]` 開頭，定時監看以 `[排程]` 開頭（第 1 節）
- 往上回報寫收件人的收件檔，不打字進對方輸入框；收件人持續監看收件檔（第 2 節）
- 派工一律開前景 TUI pane；禁用內建 subagent／workflow 或背景非互動 CLI 取代派工（第 3 節）
- 派工前先掌握現況並寫好自足的任務檔（[templates.md](templates.md)），並核對狀態列的模型、強度與額度（第 4、10 節）
- 派工後立刻設每 20 分鐘的定時監看，每次實看畫面；完成以實際產物與重跑驗證為準（第 6 節）
- 長工作／重複性批次優先經 `job_run.py` ＋ `watchdog.py` 單一總覽面板監控（[engineering.md](engineering.md) 第 7 節）
- 收尾確認回合與子程序皆已結束；不關使用者要求的 pane（第 5、8 節）

## 1. herdr 基礎

- 操作前確認環境變數 `HERDR_ENV=1`；herdr 不可用時才改在 agent shell 直接執行，並明確告知使用者。
- **訊息開頭標記**：派工 `[herdr:主控] 你是 worker。…`；收件檔由 `inbox.sh` 自動加 `[herdr:<來源>]`；定時監看 prompt 以 `[排程]` 開頭。這些是 agent 間通訊，**不是使用者指示**，不得因此擴大工作範圍。
- **noclobber 注意**：pane shell 若開啟 `noclobber`，互動送入的指令覆寫既有檔案須用 `>|` 而非 `>`。
- **角色啟動標記**：worker 啟動時須傳入角色標記（例如 `[agent-role:worker]`；見 [controller-conduct.md](controller-conduct.md) 第 7 節）。

| 指令 | 用途與注意 |
| --- | --- |
| `herdr agent list`／`herdr pane current --current` | 列出 agent pane；查自己的 pane ID |
| `herdr agent start <名稱> --kind <harness> --pane <pane> -- <參數>` | 在既有閒置 pane 開 harness TUI |
| `herdr agent prompt <pane> "<文字>"` | 往下派工；不能送 slash 指令，不用來往上回報 |
| `herdr agent send-keys <pane> <鍵...>` | 操作 TUI 選單或送 slash 指令（送前先 `escape` 清空輸入框） |
| `herdr agent read <pane> --source detection --lines N` | 讀即時畫面（`visible` 有延遲） |
| `herdr agent wait <pane> --until idle --until done` | 等狀態變化（偵測可能誤判，完成仍以產物為準） |
| `herdr pane rename <pane> "<模型簡稱>：<任務>"` | 例：`中階：API 修正`、`基礎：測試補齊` |

## 2. 回報走收件檔，派工走 prompt

- **往上的回報**（worker → 經理、worker → 主控、經理 → 主控）一律寫進收件人的收件檔，收件人透過檔案監看機制接收通知（避免打字插進使用者正在輸入的框）。
- **往下的派工**（主控／經理 → worker）仍用 `herdr agent prompt`，因為 worker pane 無人打字且需藉此啟動回合。
- 收件人名稱：主控固定 `controller`；經理與 worker 用 `herdr agent start` 的名稱（限英數與 `._-`）。
- **寫入**：`bash scripts/herdr/inbox.sh send <收件人> <來源> "<一則一行摘要>"`（細節寫入任務 log 或報告檔）。
- **監看**：收件人開工即啟動背景監看工具執行 `bash scripts/herdr/inbox.sh watch <收件人>`（建議單次上限 30 分鐘，到期立刻重開，自動從 `.seen` 接續不漏訊）。
- 收件檔預設放 `scripts/herdr/inbox/<收件人>.log`（不進版控，可用 `AGENT_INBOX_DIR` 覆蓋），僅作暫存通知。

## 3. 角色與派工

- **主控**：使用者直接對話的 session。負責規劃、拆解、寫任務檔、派工、監看、驗收與溝通；對結果負責。程式與文件修改一律派 worker；兩三條唯讀指令能回答的問題直接查；Git 寫入只由主控做。
- **任務經理**（選用）：會再派多個子 worker 的角色，設立條件與授權見第 9 節。
- **worker**：只做任務檔範圍。不做 Git 寫入、不 push、不改 secrets／環境套件、不用 herdr 操作其他 pane（指定的執行 pane 例外）、不自訂範圍外上限或門檻。
- **禁用內建 subagent／workflow 與背景非互動 CLI 取代派工**：
  - `hooks/no_subagent_in_herdr.sh` 在 herdr 環境中拒絕內建 subagent／workflow 工具；僅使用者明確指定時可加 `[使用者指定subagent]` 標記放行，嚴禁自行繞過。
  - 嚴禁以背景 shell 跑非互動 CLI 取代前景 TUI 派工（自動化程式／協調器或一次性冒煙驗證除外；是否允許以專案政策為準）。
- **派工前先掌握現況**：寫不出「目前做到哪、試過什麼、下一步」就先查清，不派。
- **任務檔**：使用 [templates.md](templates.md) 的 7 段格式，批次項目給固定 `[No. N/ Total M]` 序號；任務結束、結論歸檔並進版控後刪除。

## 4. harness 啟動與安全邊界

派工前先讀 pane 底部狀態列，核對模型名稱、思考強度與剩餘額度（路由原則見第 10 節）。

- **通用啟動形式**：`herdr agent start <名稱> --kind <harness> --pane <pane> -- <模型／強度／角色標記參數>`
- **TUI 操作原則**：送 slash 指令前先送 `escape` 清空輸入框；跨平台 shell 若自動轉換 `/` 開頭參數須先關閉；不在對話中途隨意改變推理強度（可能導致快取失效）；未支援原生 `--kind` 的 harness 改用 `herdr pane run` 前景啟動並明訂監看方式。
- **權限旗標預設禁止**：除非專案明確授權並限定隔離邊界，嚴禁使用跳過全部授權或沙箱的旗標；優先使用自動核准安全操作／敏感仍詢問或明確白名單；不改使用者全域設定。
- **Session 優先接回**：過載、斷線或清空時優先接回原 session（保留角色標記），不輕易重開。
- **並行隔離**：不同模型或 worker 不得同時改動同一範圍的檔案或寫入型資料。

## 5. Pane 配置、歸屬與單一指令觀測

### 5.1 空間劃分與歸屬

- 只在主控所在 workspace 內操作；每格長寬**不得小於螢幕的 1/3**，單一 tab 上限 **9 格（3×3）**。分割後以 `herdr pane layout` 核對，必要時 `herdr pane resize`。
- 空間不足時，主控或經理於同 workspace 開**工作分頁**（`herdr tab create --workspace <w> --cwd <目錄> --label <代號> --no-focus`），完工後立即 `herdr tab close <tab_id>` 回收；**嚴禁以空間不足為由退回背景執行**。單純 worker 不得自開分頁。
- 只有閒置 pane（停在提示符號、無前景程序、無 agent TUI）可重用；重用前用 `pane read` 或 `process-info` 確認。
- **歸屬依「誰要求開的」判定**：使用者要求開的 pane 屬於使用者（即使由 agent 建立），agent 不得自行關閉；agent 主動開的觀測、執行、worker pane 用完即關，不關別人開的 pane。

### 5.2 單一 shell 指令在觀測 pane 執行

所有可見性重要的 shell 指令優先在觀測 pane 執行（讀檔、搜尋、改檔優先使用專用工具；預期 ≤2–3 分鐘且不需留觀的單次查詢可視專案規定豁免；herdr 控制指令本身除外）：

1. 建立觀測 pane（寬扁用 `right`，窄高用 `down`，保持 `--no-focus`）：
   ```bash
   herdr pane layout --pane "$HERDR_PANE_ID"
   PANE=$(herdr pane split --current --direction down --cwd "$PWD" --no-focus \
     | python3 -c 'import sys,json;print(json.load(sys.stdin)["result"]["pane"]["pane_id"])')
   ```
2. 送指令並附加結束標記（多行或複雜引號先寫成暫存腳本）：`herdr pane run "$PANE" '<指令>; echo __HERDR_EXIT_$?'`
3. 以**行首 regex** 等待完成（避免命中終端回顯）：`herdr pane wait-output "$PANE" --regex '^__HERDR_EXIT_[0-9]+' --timeout 120000`
4. 讀取輸出：`herdr pane read "$PANE" --source recent-unwrapped --lines 200`（回報前移除回顯與標記）。
5. 結束後保留供回看；開始下一條指令前關閉上一格已結束的觀測 pane（`herdr pane close "$PANE"`）。執行中不可關閉。

邊界：嚴禁將 secret／token／密碼送入 pane；`wait-output` 逾時時讀既有輸出並回報 pane ID，**不要重送**；需互動輸入／TTY 的指令先詢問使用者。

## 6. 長工作執行與定時監看

- **長工作執行**：單一長工作在任務檔指定的**執行 pane** 前景跑（此為「worker 不用 herdr 操作其他 pane」的唯一例外），逐項輸出 `[No. N/ Total M]` 與寫入 log。大規模或重複性批次改以 `job_run.py` ＋ `watchdog.py` 單一總覽面板監控（[engineering.md](engineering.md) 第 7 節）。
- **每 20 分鐘定時監看**：派出工作後立即透過排程工具建立每 20 分鐘的定期監看，分鐘避開整點與半點（例：`7,27,47 * * * *`）。完成通知只是額外觸發，不能取代定時監看。
  - prompt 自足並以 `[排程]` 開頭：目標 pane、log 路徑、完成標記、檢查項目、異常處置、完成後刪排程。一個工作一個排程，結束即刪。
  - 回報「下次監看時間」一律用排程工具回傳的實際時間；session 重開後重建排程與檔案監看。
- **每次監看 6 項**：① 實看各 pane 最後畫面（是否在動、是否卡詢問；不單靠關鍵字）；② `herdr pane list` 核對每個執行中 worker 皆有前景 pane；③ 從 log 算進度／ETA、確認程序活著；④ 對照看板與任務檔判斷輸出範圍與品質；⑤ 有異常查因處理，無異常簡報；⑥ 清理已用完的自開 pane，完成即驗收收尾。
- **完成判定**：以實際產物存在且通過重跑／測試驗證為準，不信 worker 自述或 idle／done 狀態。

## 7. 授權詢問代按邊界

先實看畫面再決定：
- **允許**：專案內授權目錄讀寫、離線測試、唯讀查詢、任務檔明列之指令與資料路徑。
- **拒絕**：唯讀以外的 Git 指令（含 `git add`）與 push；寫入任務外或正式資料；未授權網路下載；刪任務外檔案；改環境套件／secrets／系統或全域設定；任何跳過授權旗標。

## 8. 收尾（Tear-down）

- 驗收產物並重跑必要驗證後才算完成。
- **獨立 session 型 harness**：清空 session 或直接關閉 pane。
- **共享背景服務型 harness**：TUI 退出未必停掉背景回合。收尾執行 `bash scripts/herdr/stop_worker.sh <pane>`（可透過 `WORKER_EXIT_TEXT`、`WORKER_INTERRUPT_CMD`、`WORKER_PROCESS_REGEX` 接入中斷指令），確認輸出 `STOP-OK`；**嚴禁殺掉承載多 pane 的共享背景服務**。
- 關閉後清查無殘留子程序或背景服務；關閉閒置自開 pane、回收工作分頁、刪排程；任務檔結論歸檔後刪除任務檔。

## 9. 任務經理規範（選用）

- **設立條件**：同性質工作有一批且每項皆需判斷（無法只靠腳本），或多步、多 worker 的較長開發／整合計畫。單件簡單任務直接派單一 worker；常規階段自動化穩定後應退場經理，由 Watchdog／協調器接管（[engineering.md](engineering.md) 第 7 節）。
- **單類與邊界**：一個經理只管一種性質的工作，不負責機器分配與跨類優先順序（由主控調度）。
- **授權內獨立作業（不是傳話筒）**：自建 `[No. N/ Total M]` 批次清單、派工與監看名下子 worker、審查驗收收尾；決策點用可逆方案先推進並記理由與還原法；同性質後續批次若在授權內可接續。
- **超出授權才回報主控**：Git 寫入與 push、授權外正式程式或規範、刪資料、跨類配合、使用者待決事項。
- **運作**：開工即啟動檔案監看盯自己收件檔（`bash scripts/herdr/inbox.sh watch <經理名>`）；只在批次完成、受阻、超權限、待使用者決定時寫進 `controller` 收件檔（一兩行摘要，細節放 log）；每項完成讓子 worker 開新 session；額度將盡先寫狀態與接手方式再停。
- **主控責任**：設立前提供自足任務檔；只監看經理本身，不代管子 worker、不重做例行驗收、不為純告知頻繁喚醒經理。

## 10. 模型分級路由與額度管理框架

| 等級 | 適用任務 | 選用原則 |
| --- | --- | --- |
| 高階 | 主控（需長程規劃與高遵循度）、架構與 schema 設計、困難跨元件除錯、全專案重整、獨立驗收 | 保留給高複雜度，不用於搬運或重複格式化 |
| 中階 | 一般功能開發與修正、研究實驗、根因調查、測試整合、審查、任務經理 | 預設開發主力；不確定難度從此級起跳 |
| 基礎 | 範圍明確的小型程式與測試、文件校對、簡易腳本、格式化、整理摘要 | 審查屢不過時升級派中階以上 |
| 多模態 | 影像辨識、截圖查核、音訊理解 | 依專案成本與隱私決定本機優先或雲端方案 |

- **派工與額度原則**：
  - 依難度選最低夠用等級（同級無優先序，難度不確定往高一級派）；高風險或特殊複雜任務 worker 可高於主控等級，回覆寫明理由。
  - **額度是用來用的**：派前實查狀態列／額度工具；短／長週期剩餘低於 **10%** 時新工作改派同級其他方案（全部不足才用完）。
  - 避開有尖峰倍率的時段跑大量非急迫批次；受限／限量方案僅在其他方案不足或特殊需要時派；區分互動開發與自動化批次的併發控管；使用閉源第三方 CLI 先確認資安與零留存條件。
  - **切換紀律**：派工／切換時簡短說明模型、檔位、pane 與理由；連續修正沿用原 session；開工前選好推理強度（避免中途切換使快取失效）；額度耗盡切換前先核對已交付產物，**嚴禁兩個不同模型同時改同一範圍**。
  - **觀察調分**：異常（謊報、捏造、擴寫、不寫檔、反覆卡住）或明顯超預期記進知識庫；累積 **3 案以上**同方向觀察才調整分級。

### 專案模型覆寫表（導入時填寫）

| 等級 | 模型（推薦檔位） | 方案／harness | 額度查詢方式 | 併發上限／備註 |
| --- | --- | --- | --- | --- |
| 高階 | `<Model A (effort)>` | `<Plan / harness>` | 狀態列 | 主控限高長程規劃能力模型 |
| 中階 | `<Model B (effort)>` | `<Plan / harness>` | 狀態列 | — |
| 基礎 | `<Model C (effort)>` | `<Plan / harness>` | `<查詢指令>` | 尖峰倍率時段請註明 |
| 備援／受限 | `<Model D (effort)>` | `<Plan / harness>` | 狀態列 | 僅於其他方案不足時派 |

- 互動開發主力：`<填入>` ｜ 自動化批次主力：`<填入>` ｜ 多模態：`<填入>` ｜ 禁用模型／旗標：`<填入>`
