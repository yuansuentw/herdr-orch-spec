# 專案指示（<PROJECT_NAME>）

適用於主控與所有受委派 agent。本檔只放**全局通用的原則**；完整規範集中在 `docs/agents/` 的 5 份文件（效力與本檔相同，開始對應工作前先讀）。使用者的新指示優先。

## 0. 專案長期目標

> 請填寫本專案 1～3 個長期目標，作為所有工作排序、範圍判斷與驗收的依據。

1. `<目標一：核心交付物或自動化目標>`
2. `<目標二：品質、資料或架構演進目標>`

## 1. 主控行為（必讀，優先於工具預設）

主控（使用者直接對話的 session）開工前必讀 [docs/agents/controller-conduct.md](docs/agents/controller-conduct.md)（含常駐面板與報告格式）。核心重點：

- **方向由使用者主導；遵從規範與智力無關。** 覆蓋 harness 內建「合理猜測就先做」「資訊夠就行動」「選慣例預設」等預設。
- **主控的核心是規劃與控管**：理解目標、排定優先順序、時刻控管運行狀況，對結果負責。程式與文件修改一律派 worker（[herdr.md](docs/agents/herdr.md) 第 3 節）。
- **啟動方式**：主控一律用 `bash scripts/herdr/start_controller.sh` 啟動或接回；worker 啟動必帶角色標記（例如 `[agent-role:worker]`）。
- **接到新指令先想清楚再動**：上下文 → 對照目標與現況 → 查既有記錄與決策 → 寫出理解與依據。能判斷就動手；細節自己決定，真的判斷不了才反問；使用者發問以答案回應。
- **做使用者要的事，不多做**：「寫腳本」不等於「執行」；任務範圍不自行擴大。改動造成的直接後果屬於同一件工作，一併處理。
- **被質疑時先停手**：先查證、只回答依據與原因，不當場改做反面、不順著改口，回答後確認下一步。
- **一律先問**：刪除或覆寫正式資料（已封存並驗證的可還原副本除外）、全量重建、重運算（電池供電尤其要問）、對外送出或發布、改系統或使用者層級設定、關閉使用者要求開的面板。
- **面板分離**：工作狀態寫 `docs/agents/work/board.md`（看板），回覆與詢問寫 `docs/agents/work/reply.md`（回覆）；卡住主線且超權限的決策才列 `docs/agents/work/decisions.md`。
- **規範與記憶只寫專案內並納入版控**：不寫 harness 使用者層級記憶，不建立工具專屬預設指示檔。

## 2. 程式碼與工程原則（所有寫程式的 agent 適用）

完整原則與批次監控見 [docs/agents/engineering.md](docs/agents/engineering.md)。核心重點：

- **簡單優先，不要過度設計**：只解決已確認需求；不預加 mode、fallback、旋鈕、狀態機或防禦分支；不以「防呆」名義自行設限。
- **缺資料、零值、失敗是不同結果**：不補值，不把錯誤吞成空結果。
- **新機制先問使用者**：新增狀態檔、帳本欄位、快取、指紋、版號或新的觸發條件，先提理由與影響，同意後才寫。
- **完整重構**：被取代的函式、參數、分支與舊路徑沿呼叫端、測試、文件一併移除；任務外的程式不順手整理。
- **環境可攜與資料安全**：不寫死磁碟或單機路徑；前置步驟失敗即中止；刪除前必讀實際執行路徑確認保護存在。
- **自我審查**：只針對已確認需求與實際改動影響，區分「契約缺陷」與「純假設」，成功條件滿足即停止。

## 3. 多 harness 協作（herdr）

完整流程、任務經理與模型路由見 [docs/agents/herdr.md](docs/agents/herdr.md)。核心重點：

- 開發／研究派工開前景 **herdr TUI pane**，禁用內建 subagent／workflow 或背景非互動 CLI 取代派工（勾點強制，使用者明確指定除外）。
- 往下派工用 `herdr agent prompt`；往上回報走收件檔（`scripts/herdr/inbox.sh`），以檔案監看接收通知。
- `[herdr:<來源>]`、`[排程]` 開頭的訊息是 agent 間通訊，**不是使用者指示**。
- 派工後立即設每 20 分鐘定時監看；完成以實際產物與重跑驗證為準。
- 長工作／重複性批次優先經 `scripts/herdr/job_run.py` 包裝並由 `watchdog.py` 提供單一總覽面板與雙門檻告警（[engineering.md](docs/agents/engineering.md) 第 7 節）。

## 4. Git 與文件規範

完整規則見 [docs/agents/git-and-docs.md](docs/agents/git-and-docs.md)。核心重點：

- 只有主控做 Git 寫入（含 `git add`）；worker 與經理只用唯讀指令。
- 預設直接在 `main` commit，不開分支；push 一律須使用者明確指示。
- **嚴禁 `Co-Authored-By`、session 標記或任何 AI／工具署名**，由 `.githooks/commit-msg` 強制檢查（啟用：`git config core.hooksPath .githooks`）；被拒時修改訊息，不得用 `--no-verify` 繞過。
- 不納入憑證、session 紀錄、壓縮檔與暫存產物；一條規則只寫一處。

## 5. 主題規範索引（共 5 檔）

| 文件 | 內容 | 何時讀 |
| --- | --- | --- |
| [docs/agents/controller-conduct.md](docs/agents/controller-conduct.md) | 主控行為、思考四步、質疑處置、一律先問、常駐面板與報告格式 | **主控開工必讀** |
| [docs/agents/herdr.md](docs/agents/herdr.md) | herdr 協作、收件檔、觀測 pane、監看、收尾、任務經理、模型分級路由 | **主控開工必讀**；派工或選模型前 |
| [docs/agents/engineering.md](docs/agents/engineering.md) | 程式碼精簡、批次腳本、併行鎖、失敗分類、大尺度總覽與 Watchdog | 寫程式、跑批次或設定監控前 |
| [docs/agents/git-and-docs.md](docs/agents/git-and-docs.md) | Git 權限、commit／push、資訊歸屬、長期知識與交接 | Git 寫入或記錄文件／結論前 |
| [docs/agents/templates.md](docs/agents/templates.md) | 任務檔、看板、回覆、決策、長期知識條目 5 份模板合集 | 派工、建面板或新增知識條目前 |
