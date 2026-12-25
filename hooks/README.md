# 通用生命週期勾點參考實作（Hooks）

本目錄提供與特定 harness 解耦的四個通用生命週期勾點腳本，採用標準 stdin/stdout JSON 介面，方便新專案依自己選用的 harness 介接。

## 1. 四個生命週期事件

| 事件（通用名稱） | 對應腳本 | 目的 |
| --- | --- | --- |
| `session-start`（啟動／接續／壓縮後） | [controller_start.py](controller_start.py) | 檢查角色與系統提示版本（必要時自動重啟），並注入必讀提示與當前任務摘要 |
| `prompt-submit`（使用者輸入提交時） | [controller_context.py](controller_context.py) | 僅對使用者親自輸入的訊息注入「先想再動」短提示；略過 `[herdr:`、`[排程]` 與 worker |
| `pre-tool-use`（工具執行前） | [controller_gate.py](controller_gate.py) | 兩道主控閘門：①開工／壓縮後讀完必讀檔前僅放行唯讀工具；②主控禁止寫入程式與文件 |
| `pre-tool-use`（委派工具） | [no_subagent_in_herdr.sh](no_subagent_in_herdr.sh) | 在 `HERDR_PANE_ID` 存在時拒絕內建 subagent／workflow 派工（除非含 `[使用者指定subagent]`） |
| `turn-stop`（回合結束時，選用） | [board_reminder.py](board_reminder.py) | 檢查看板「使用者交代」區、精簡版面、回覆面板是否更新，以及收到新回報後是否漏更看板 |

## 2. 介接新 harness 時需對應的設定

1. **環境變數**（可在專案 wrapper 或 harness 設定中傳入）：
   - `PROJECT_DIR`：專案根目錄（未設定時取 input JSON 的 `cwd` 或本目錄上層）。
   - `AGENT_PROCESS_NAME`：用於向上追蹤啟動參數的執行檔 basename（未設定時依 `CONTROLLER_CMD` 第一個詞推導）。
   - `AGENT_ROLE`：若 harness 無法從程序啟動參數分辨角色，可直接設為 `controller` 或 `worker` 作為顯式覆寫。
   - `AGENT_INBOX_DIR`：收件檔目錄（預設 `scripts/herdr/inbox/`）。
   - `AGENT_SCRATCH_PREFIXES`：允許主控寫入的額外暫存目錄前綴（以 `:` 分隔，預設 `/tmp/agent-:/private/tmp/agent-`）。
2. **工具名稱對應**：
   - 在 [controller_gate.py](controller_gate.py) 頂端的 `READ_ONLY_TOOLS`、`EDIT_TOOLS`、`SHELL_TOOLS` 填入目標 harness 實際的工具名稱。
   - 若目標 harness 的 stdin/stdout JSON 欄位與本參考實作不同（例如決策欄位或事件名），建議在專案側寫一支極薄的轉接器，不要改壞核心邏輯。
3. **無原生勾點的 harness**：
   - 若目標 harness 不支援事件勾點，至少在啟動時載入 [controller-system-prompt.md](controller-system-prompt.md) 與 `AGENTS.md`，並透過定時監看與人工／腳本驗收維持規範。
