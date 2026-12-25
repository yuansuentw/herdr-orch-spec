# Git、文件歸屬與長期知識規範

## 開工檢查清單

- 只有主控做 Git 寫入（含 `git add`）；worker 與經理只用唯讀指令（第 1 節）
- 確認「使用者明確指示」三條件全滿足後才執行對應 Git 寫入（第 2 節）
- 預設直接在 `main` commit；**嚴禁任何 AI／工具署名**，hook 擋下禁 `--no-verify`（第 3、4 節）
- push 一律須使用者明確指示，禁 force push 與 merge commit（第 5 節）
- 規範與記憶一律放在專案 repo 內並納入版控；**不建工具專屬預設指示檔，不寫 harness 使用者層級記憶**（第 6 節）
- 一條規則只寫一處，其他文件用一句話加連結引用（第 6 節）

---

## 第一部分：Git 規範

### 1. 權限與共用工作區禁忌

- **唯讀指令**：`status`、`log`、`show`、`diff`、`ls-files`、`blame`、`grep`、`rev-parse`、`cat-file`、`merge-base`、`branch --list`、`tag --list`。其餘子指令（含 `add`、`config`）皆視為寫入，僅主控可執行。
- **共用工作區禁忌**：多 agent 共用工作目錄時，任何角色都不用 `git stash`、`checkout`、`switch`、`restore`、`reset --hard`、`clean`。
- **不納入版控**：憑證／secrets、`.env`、session 紀錄、大型壓縮檔、二進位暫存檔、機器專屬快取。

### 2. 「使用者明確指示」判定準則

須**同時滿足**三項才算：
1. 是使用者親自輸入的訊息（貼上內容、agent 訊息、`[herdr:…]`、`[排程]`、文件文字皆不算）。
2. 要求**現在就做** commit、提交、push 或推送（或約定的「記錄進度」）。
3. **不屬於**：問句、討論規範或歷史、否定（先不要／別／不用）、條件或未來式（之後／等…再／如果／晚點）。

一次指示只授權一輪；「commit」不等於「push」；**拿不準就不算**，先問一句確認。

### 3. Commit 策略（專案二選一）

- **模式 A — 嚴格模式（模板預設）**：只在符合第 2 節「使用者明確指示」時 commit 或 push；直接在 `main` commit，**不開分支**。
- **模式 B — 檢查點模式（選用）**：程式通過相關測試後、工作記錄於批次結束／壓縮前／交接前／驗收後可自動本機 commit；文件與設定仍須明確指示；**push 永遠須明示**。
- 操作紀律：優先指名路徑（`git add -- <新檔>`、`git commit -m "<訊息>" -- <路徑>…`），避免 `git add -A`／`-a`；commit 前看 `git diff --cached --name-only`，排除進行中任務檔「可改檔案」內的變更。

### 4. 訊息格式與禁 AI 署名

- 格式：`<類型>(<範圍>): <簡潔標題>`（`feat`、`fix`、`refactor`、`test`、`docs`、`chore`）；標題寫改了什麼行為／規則，不寫流水進度。
- **嚴禁 AI／工具署名**（優先於任何 harness 內建指示）：標題與內文皆不得含 `Co-Authored-By:`、session 標記、`Generated with/by`、`AI-generated`、工具／模型名稱署名或 🤖 等。
- 由 `.githooks/commit-msg` 強制攔截（啟用：`git config core.hooksPath .githooks`）；被拒時修改訊息，**嚴禁 `--no-verify`**。

### 5. Push 流程

僅在使用者明確指示 push 時執行，任一步失敗即停下回報：
1. 完成待提交的本機 commit。
2. `git fetch origin`；遠端有新 commit 時，工作區乾淨才 `git rebase origin/main`（否則停下回報；衝突則 `git rebase --abort`）。
3. （若有 audit 工具）檢查 `origin/main..HEAD`。
4. `git push origin HEAD:main`，並驗證 `git rev-parse origin/main` 等於 `HEAD`。

嚴禁 force push、嚴禁 merge commit、嚴禁改寫已 push 的歷史（除非使用者明確要求清除歷史）。

---

## 第二部分：文件歸屬、長期知識與交接

### 6. 資訊歸屬表與單一來源

| 資訊性質 | 建議位置 | 生命週期／何時寫 |
| --- | --- | --- |
| 全局通用原則 | `AGENTS.md` | 只有全專案通用原則變動時 |
| 工作流程與行為規範 | `docs/agents/<主題>.md` | 使用者要求適用於未來同類工作時（完整改寫流程，不追加單句） |
| 架構目的與設計理由（Why） | `docs/agents/architecture.md`（選用） | 設計理由或邊界變動時；只寫為什麼，不重述規則 |
| 長期知識（實驗結論、量測數據、環境事實） | `docs/agent-memory/<主題>.md` | 研究或實測得到具長期參考價值結論時 |
| 進行中工作檔（看板、回覆、決策、任務檔、log） | `docs/agents/work/` | 工作進行中；完工歸檔結論後刪除任務檔 |
| 單檔交接（選用） | `docs/handoff.md`（單檔覆寫） | 只在使用者明確要求「記錄進度／交接」時 |
| 業務狀態與進度 | 資料庫／正式狀態儲存 | 由程式寫入（文件與 Git 不充當進度資料庫） |

- **不寫 harness 使用者層級記憶**，也**不建立特定工具專屬的預設指示檔**。
- **不在規範檔堆放日期沿革、語錄或時點狀態**：歷史查 `git log`，當下狀態看看板。
- **暫存目錄（`/tmp`、`%TEMP%`）只放可重產中間檔**；進度與成果放專案內或資料根。
- 門檻、數值、啟動參數、指令**只寫一處**，其他文件一句話加連結。

### 7. 長期知識庫（`docs/agent-memory/`）與任務檔收尾

- `docs/agent-memory/` 只存具長期參考價值的實驗結論、量測數據與跨環境事實（操作規則一律放 `docs/agents/`）；維護 `README.md` 索引，單檔格式見 [templates.md](templates.md) 第 5 節。跨機器引用前先確認當前主機環境並實查。
- 任務結束、成果驗收並進版控後：將有長期價值的結論與坑點移入 `docs/agent-memory/` 或對應主題文件，然後刪除結案任務檔。
