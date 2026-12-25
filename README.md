# herdr-orch-spec

本目錄是一套**不綁定特定 harness** 的多 agent 協作規範（specification）、工作檔模板與輕量輔助腳本（非獨立常駐軟體或執行引擎），可直接複製到新專案作為統一的協作與治理基礎。

> **使用原則**：所有文件均與特定業務領域、特定 harness 及單機環境解耦，導入新專案時替換 `<佔位符>` 並依下表決定可選策略即可。

---

## 目錄結構

```text
herdr-orch-spec/
├── README.md                          # 本說明：結構、核心原則、可選策略與導入步驟
├── AGENTS.md                          # 專案入口規範（精簡總則）
├── docs/
│   └── agents/
│       ├── controller-conduct.md      # 主控行為、常駐面板與報告格式
│       ├── herdr.md                   # 多 harness 協作、任務經理與模型分級路由
│       ├── engineering.md             # 程式碼精簡、批次腳本、併行鎖與 Watchdog 監控
│       ├── git-and-docs.md            # Git 規範、文件歸屬、長期知識與交接
│       └── templates.md               # 任務檔、看板、回覆、決策、知識條目模板合集
├── scripts/
│   └── herdr/
│       ├── start_controller.sh        # 主控啟動腳本模板（透過環境變數指定 harness）
│       ├── inbox.sh                   # 收件檔收發與監看腳本
│       ├── md_view.sh                 # 常駐 Markdown 面板渲染腳本（支援 --scroll）
│       ├── stop_worker.sh             # worker pane 通用收尾腳本（可接背景回合中斷指令）
│       ├── job_run.py                 # 零依賴長工作執行包裝器（心跳與進度契約）
│       └── watchdog.py                # 零依賴雙門檻看門狗與大尺度總覽面板
├── hooks/
│   ├── README.md                      # 四個通用生命週期勾點契約與介接說明
│   ├── controller-system-prompt.md    # 主控系統提示模板
│   ├── controller_common.py           # 跨平台（Linux/macOS）共用函式
│   ├── controller_start.py            # session 啟動／接續檢查參考實作
│   ├── controller_context.py          # 使用者輸入注入短提示參考實作
│   ├── controller_gate.py             # 工具執行前閘門參考實作
│   ├── board_reminder.py              # 回合結束面板檢查參考實作
│   └── no_subagent_in_herdr.sh        # 禁用內建 subagent／workflow 檢查參考實作
└── .githooks/
    └── commit-msg                     # 拒絕 AI／工具署名的 commit-msg hook
```

---

## 核心原則

| 面向 | 原則摘要 |
| --- | --- |
| 方向與紀律 | 方向由使用者主導；覆蓋 harness 內建「合理猜測就先做／資訊夠就行動／選慣例預設」；遵從規範與智力無關 |
| 接到新指令 | 必經四步：上下文 → 對照目標與現況 → 查既有記錄與決策 → 寫出理解與依據；細節主控自決，真判斷不了才反問 |
| 被質疑時 | 一律先停手查證，只回答依據與原因，嚴禁當場改做反面或順著改口，回答後依規範確認下一步 |
| 三層分工 | 主控負責規劃、拆解、派工、監看、驗收與溝通；同性質批次可設任務經理；執行工作一律派 worker |
| herdr 前景協作 | 開發／研究派工開前景 TUI pane，禁用內建 subagent／workflow；動態查 pane ID，嚴禁寫死 |
| 通訊與回報 | 往下派工走 `herdr agent prompt`；往上回報走收件檔（`inbox.sh`）＋ 檔案監看機制；訊息前綴 `[herdr:<來源>]` 與 `[排程]` 區隔使用者輸入 |
| 監看與驗收 | 派工後設每 20 分鐘定時監看，每次實看畫面；長工作與批次搭配 `job_run.py` ＋ `watchdog.py` 單一總覽面板與雙門檻告警；完成以實際產物與重跑驗證為準 |
| pane 配置與歸屬 | 每格 ≥1/3 螢幕、單 tab 上限 9 格；`noclobber` 注意 `>|`；使用者要求開的面板不可關閉，agent 主動開的用完即關 |
| 面板分離 | `board.md`（看板）、`reply.md`（回覆）、`decisions.md`（決策）透過 `md_view.sh` 獨立顯示；不覆寫未處理回覆；看板精簡約 20 行 |
| 共享背景服務收尾 | TUI 退出未必會中斷背景回合；收尾須確認對應回合已中斷且程序結束，嚴禁殺掉承載多 pane 的共享背景服務 |
| Git 鐵律 | 只有主控做 Git 寫入（含 `git add`）；直接 commit 於 `main`（或依專案設定）；**嚴禁 AI／工具署名**，hook 攔截且禁 `--no-verify` |
| 記憶與規範 | 規範與記憶只寫在專案內並納入版控；不寫 harness 使用者層級記憶，不建立工具專屬預設指示檔；一條規則只寫一處 |
| 工程與安全 | 程式碼精簡（只解已確認需求、不以防呆自行設限、新機制先問、完整重構）；前置失敗即中止；刪除前確認保護存在；高風險動作一律先問 |

---

## 專案可選策略

| 議題 | 嚴格預設（模板預設） | 彈性選項 | 調整位置 |
| --- | --- | --- | --- |
| 系統提示載入 | 整份替換預設提示（`replace`） | 附加至提示尾端（`append`） | `CONTROLLER_PROMPT_MODE` |
| 主控改文件權限 | 程式與文件都派 worker（硬擋） | 允許主控編修規範文件（改前須確認） | `hooks/controller_gate.py` `EXTRA_ALLOWED_BASES` |
| 被質疑回答後 | 一律先確認下一步 | 未改方向／範圍且授權內→寫明依據直接做；否則必確認 | `docs/agents/controller-conduct.md` |
| 自動本機 commit | 一律等使用者要求才 commit | 通過測試的程式與檢查點工作記錄可自動本機 commit（push 永遠須明示） | `docs/agents/git-and-docs.md` |
| 非互動模式與跳過授權旗標 | 禁止非互動派工與跳過授權旗標 | 僅在明確授權之自動化與隔離目錄內放寬 | `docs/agents/herdr.md` |
| 工作檔目錄 | `docs/agents/work/`（扁平只有檔案） | `docs/work/<工作>/`（子目錄分類） | `hooks/controller_common.py` `WORK_REL` |
| 收件檔與狀態檔位置 | `scripts/herdr/inbox/`、`active_jobs/` | 透過環境變數覆蓋 | `AGENT_INBOX_DIR`、`AGENT_JOBS_DIR` |

---

## 套用到新專案的步驟

1. **複製模板檔案**到新專案根目錄：
   - `AGENTS.md`
   - `docs/agents/`
   - `scripts/herdr/`
   - `hooks/`
   - `.githooks/`
   - `.gitignore`（或將忽略規則併入既有檔）
2. **替換佔位符**（搜尋 `<` 或 `PROJECT`）：
   - `AGENTS.md`：專案名稱、長期目標
   - `hooks/controller-system-prompt.md`：專案名稱與核心目標
   - `hooks/controller_common.py`：`WORK_REL`、`REQUIRED_READS`、`WORKER_MARK`、`LAUNCH_ENV`
   - `docs/agents/herdr.md` 第 10 節：依當下訂閱方案填寫實際模型與 harness 覆寫表
3. **介接至你選用的 harness**（詳見 `hooks/README.md`）：
   - 設定 `CONTROLLER_CMD`（及必要時的提示旗標與工具名稱對應），將 `hooks/` 內的腳本掛載到該 harness 的生命週期勾點設定檔。
   - 若某 harness 無原生勾點，至少透過啟動提示載入 `hooks/controller-system-prompt.md` 與 `AGENTS.md`，並搭配 `watchdog.py` 與人工／腳本驗收維持規範。
4. **啟用 Git hook 與可執行權限**：
   ```bash
   git config core.hooksPath .githooks
   chmod +x .githooks/commit-msg scripts/herdr/*.sh scripts/herdr/*.py hooks/no_subagent_in_herdr.sh
   ```
5. **啟動主控與常駐面板**（需在 herdr 環境內）：
   ```bash
   CONTROLLER_CMD="<你的 harness 指令>" bash scripts/herdr/start_controller.sh
   # 另外的常駐面板：
   bash scripts/herdr/md_view.sh docs/agents/work/board.md
   bash scripts/herdr/md_view.sh docs/agents/work/reply.md --scroll
   python3 scripts/herdr/watchdog.py --inbox-to controller
   ```
   並從 `docs/agents/templates.md` 複製初始 `board.md`、`reply.md`（需要時加 `decisions.md`）至 `docs/agents/work/`。
