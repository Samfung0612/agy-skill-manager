# Universal Agent Skill Manager — User Stories & Product Spec

> **產品定位**：一個 **Agent-Agnostic（唔綁死任何單一 Agent）** 嘅本機 Skill 管理平台（Web UI + CLI）。  
> 用單一中央 Skill Library（Git 倉庫）作為唯一真相來源（Single Source of Truth），透過 **Symlink** 靈活分發到任何 AI Agent / Harness（Antigravity、Codex、DeepSeek Harness、Claude Code 或任何自訂目錄），同時提供外部生態（GitHub、`skills.sh`、`ClawHub`）嘅發現與安裝入口。

---

## 1. 核心架構模型（General Design）

唔再針對某個 Agent 寫死邏輯，整個系統只圍繞三個抽象概念：

1. **Skill Library（中央技能庫）**：本機任何一個 Git 倉庫（由用戶透過設定檔 `~/.config/skill-manager/config.json` 或首次啟動精靈指定，絕不 hardcode 路徑），儲存所有真正嘅 Skill 資料夾（`SKILL.md`、`scripts/`、`references/` 等）。
2. **Target（目標 Agent / 目錄）**：任何讀取 `skills/` 目錄嘅工具都只係一個可配置嘅 Target（存於 `~/.config/skill-manager/config.json`）。每個 Target 有名稱、路徑、模式（`symlink` 或 `readonly`）。
3. **Registry（發現來源）**：外部 Skill 來源（GitHub Repo、`skills.sh`、`ClawHub`），全部經由同一套流程：**搜尋 → 預覽 `SKILL.md` → 安裝到中央 Library → 揀選啟用到邊幾個 Target**。

```mermaid
flowchart LR
    subgraph Registries ["Discovery Registries"]
        GH["GitHub Repos"]
        SH["skills.sh"]
        CH["ClawHub"]
    end

    LIB["Central Skill Library<br/>(Git Repo / Single Source of Truth)"]

    subgraph Targets ["Configurable Targets (Symlinks)"]
        T1["Antigravity<br/>~/.gemini/config/skills"]
        T2["Codex<br/>~/.codex/skills"]
        T3["DeepSeek Harness<br/>~/.dsh/skills"]
        T4["Any Custom Agent<br/>~/.claude/skills, workspace..."]
    end

    GH & SH & CH -->|"Install / Update"| LIB
    LIB -->|"Enable = ln -s<br/>Disable = rm symlink"| T1 & T2 & T3 & T4
```

**關鍵設計保證**：開關任何 Target 嘅 skill 只係建立或移除該 Target 目錄下嘅 **symlink**，完全唔會改動中央 Library 嘅檔案，亦永遠唔會污染 Git 狀態。

---

## 2. Epics & User Stories

### Epic 1：通用 Target 管理與跨 Agent 分發（Agent-Agnostic Core）

#### US-1.1 自訂與自動偵測 Targets
- **As a** 同時用多個 AI coding agent / harness 嘅開發者
- **I want** 系統自動偵測本機常見嘅 agent skills 目錄，亦俾我手動新增／編輯／移除任何自訂 Target（包括特定專案嘅 `.agents/skills`）
- **So that** 日後轉用或者加新嘅 agent 工具時，唔使改 code 就可以即時納入管理。
- **Acceptance Criteria**：
  - 首次啟動時自動掃描常見路徑（如 `~/.gemini/config/skills`、`~/.codex/skills`、`~/.dsh/skills`、`~/.claude/skills`）並建議加入。
  - 可透過 Web UI 或 CLI 新增自訂 Target（指定名稱、路徑、類型 `editable` / `readonly`）。
  - 設定保存在本機設定檔（唔會寫入中央 Git repo）。

#### US-1.2 跨 Target 矩陣開關（零 Git 污染）
- **As a** 喺不同 agent 有不同工作習慣嘅用戶
- **I want** 喺單一介面用矩陣開關（例如每個 skill 對應 `[AGY] [Codex] [DSH]` 嘅 toggle）控制邊個 Target 啟用邊個 skill
- **So that** 我可以喺 AGY 停用某個 skill 而唔影響 Codex/DSH，同時唔怕手多將「停用狀態」commit 上 GitHub。
- **Acceptance Criteria**：
  - 開啟某 Target 嘅 skill：喺該 Target 目錄建立指向中央 Library `<skill>` 嘅 symlink。
  - 關閉某 Target 嘅 skill：只移除該 Target 目錄下嘅 symlink（若該位置係實體資料夾而唔係 symlink，必須先提示警告，絕唔直接刪除實體檔）。
  - 開關前後，中央 Library 嘅 `git status` 維持完全不變。
  - 支援批量操作（例如「一鍵同步全部到 AGY」、「只啟用特定分類」）。

#### US-1.3 現有實體目錄安全遷移（Adoption / Migration）
- **As a** 之前已經喺某啲 agent 目錄直接 clone 或複製咗 skills 嘅用戶
- **I want** 系統幫我比對 Target 目錄同中央 Library 嘅差異，一鍵將實體資料夾安全轉換成 symlink
- **So that** 我唔會遺失任何本地改過嘅 skill，亦唔使手動逐個搬檔。
- **Acceptance Criteria**：
  - 偵測 Target 入面邊啲係「實體資料夾」、邊啲係「有效 symlink」、邊啲係「斷裂 symlink」。
  - 遷移前顯示 diff 摘要（中央庫已有且一致／有差異／只存在於 Target）。
  - 提供「匯入中央庫並轉 symlink」或「保留本地獨立副本」選項。

#### US-1.4 唯讀系統與插件 Skills 統一檢視
- **As a** 想全面掌握某個 agent 而家載入緊咩能力嘅用戶
- **I want** 喺同一個搜尋介面一併睇到各個 agent 嘅 Built-in / Plugin skills（標記為唯讀）
- **So that** 我可以搜尋同檢視所有可用 skills，知道有冇命名衝突（override）。
- **Acceptance Criteria**：
  - 唯讀來源清楚標註來源（如 `Built-in`、`Plugin: notion`）且鎖定開關。
  - 若同一 Target 下有同名 skill 覆蓋優先級，於 UI 顯示提示。

---

### Epic 2：中央 Library 與 GitHub 同步

#### US-2.1 乾淨嘅 Git 同步管理
- **As a** 用 GitHub 備份同跨機同步 skills 嘅用戶
- **I want** 喺 Web UI 同 CLI 直接睇中央 Library 嘅 `git status`、diff、commit log，並一鍵 `fetch` / `pull` / `commit & push`
- **So that** 唔使離開工具就可以管理自己嘅 skill 庫版本。
- **Acceptance Criteria**：
  - 顯示當前 branch、remote URL、ahead/behind 數量、變更檔案清單與逐檔 diff。
  - 支援自訂 commit message，分開「只 Commit」同「Commit & Push」。

#### US-2.2 敏感檔案防呆保護（Secret Hygiene）
- **As a** 可能會喺本機 skill 目錄放過 `.env` 或測試憑證嘅用戶
- **I want** 系統喺 `git sync` 前自動偵測疑似敏感檔案（如 `.env`、`.secret`、`*.key`、`*token*`）並攔截或提醒加入 `.gitignore`
- **So that** 唔會一鍵 push 唔小心洩漏 API key 上 GitHub。
- **Acceptance Criteria**：
  - 偵測到高風險 untracked/modified 檔案時顯示紅色警告，預設唔納入一鍵 sync，並提供「加入 `.gitignore`」快捷按鈕。

---

### Epic 3：發現、篩選與安裝外部 Skills（Discover）

#### US-3.1 從任意 GitHub Repo 揀選安裝
- **As a** 喺 GitHub 搵到他人分享嘅 skills repo 嘅用戶
- **I want** 貼上一個 GitHub URL（或管理已收藏嘅 Git 倉庫清單），掃描裡面所有 `SKILL.md`，預覽內容後揀選邊幾個安裝到我嘅中央 Library
- **So that** 我只需要拎走我想要嘅 skill，唔使成個 repo 垃圾都裝晒落嚟。
- **Acceptance Criteria**：
  - 支援輸入 `owner/repo` 或完整 GitHub URL（含 subdirectory）。
  - 列出該 repo 內所有可安裝 skills、描述及是否已安裝。
  - 安裝後記錄來源 metadata（repo URL、commit hash、安裝時間），方便日後檢查更新。

#### US-3.2 瀏覽與搜尋 `skills.sh`
- **As a** 想發掘熱門社群 skills 嘅用戶
- **I want** 喺「發現技能」分頁直接搜尋 `skills.sh`，睇到安裝量、作者 repo、預覽 `SKILL.md` 並一鍵安裝
- **So that** 唔使手動去網頁搵完再 clone 再複製路徑。
- **Acceptance Criteria**：
  - 支援關鍵字搜尋並顯示結果（名稱、來源 repo、安裝數）。
  - 點擊可預覽完整 `SKILL.md`（無需先安裝）。
  - 一鍵下載到中央 Library，並可即時揀選啟用到邊幾個 Target。

#### US-3.3 瀏覽與搜尋 `ClawHub`（附兼容性標示）
- **As a** 想跨生態參考 ClawHub 技能嘅用戶
- **I want** 喺同一「發現技能」分頁搜尋同預覽 ClawHub skills，同時睇到該 skill 有冇依賴特定 runtime / 專屬工具
- **So that** 我知道邊啲係純 prompt skill 可以直接跨 agent 用，邊啲需要微調。
- **Acceptance Criteria**：
  - 支援搜尋同預覽 ClawHub 條目。
  - 自動掃描 `SKILL.md` 有冇引用非標準工具／特定 harness 語法，於 UI 顯示「通用」或「可能需調整工具依賴」標籤。

#### US-3.4 回收站（Soft Delete）
- **As a** 定期整理中央 Library 嘅用戶
- **I want** 刪除唔再需要嘅 skill 時先移去本機回收站（同時自動清理各 Target 嘅斷裂 symlink），確認無誤先永久刪除
- **So that** 整理 GitHub 庫時唔怕手快刪錯嘢。
- **Acceptance Criteria**：
  - 移除 skill 時自動清理指向該 skill 嘅所有 Target symlinks。
  - 回收站支援一鍵還原或永久清空。

---

### Epic 4：本機操作體驗（Web UI + CLI）

#### US-4.1 優雅啟動與關閉
- **As a** 日常喺本機開關 Web UI 嘅用戶
- **I want** 喺 Web UI 右上角有「停止 Server」掣，喺 CLI 亦有 `stop` / `status` 指令
- **So that** 用完可以一鍵乾淨關閉，唔使手動 `lsof` 或 `pkill`。
- **Acceptance Criteria**：
  - 啟動時寫入 PID 檔（如 `~/.config/skill-manager/server.pid`）。
  - Web UI 點擊「停止 Server」或 CLI 執行 `stop` 均會優雅關閉 HTTP server 並清理 PID 檔。

#### US-4.2 CLI 與 Web UI 能力一致
- **As a** 習慣喺 terminal 做事嘅開發者
- **I want** 核心操作（`list`、`targets`、`enable/disable <skill> --target <name>`、`discover`、`install`、`git sync`、`serve`、`stop`）全部有對應 CLI 指令並支援 `--json`
- **So that** 我可以喺 script 或其他 agent 裡面直接呼叫。

---

## 3. 非功能性需求與開源規範（Public Repo Hygiene）

- **零 Hardcode 個人路徑**：程式碼、測試、預設設定與文件內一律不可出現任何個人目錄或使用者名稱（如 `/Users/<name>/...`、`~/Documents/...`）。
- **外部化設定（XDG Standard）**：所有用戶個人路徑（Library 路徑、Targets 清單、收藏 GitHub Repos）統一存放於 `$XDG_CONFIG_HOME/skill-manager/config.json`（預設 `~/.config/skill-manager/config.json`），並支援環境變數（如 `SKILL_MANAGER_CONFIG`、`SKILL_LIBRARY_DIR`）及 CLI 參數覆寫。
- **首次啟動精靈（Onboarding）**：若未設定 Library 路徑，Web UI 同 CLI 會引導用戶選擇或初始化中央 Library，並自動偵測本機已安裝嘅 Agent Targets 供用戶勾選。
- **零外部依賴**：維持 Python 3.9+ 標準庫即可運行，任何人 `git clone` 落嚟即開即用。

---

## 4. 建議分期路線圖（Phased Rollout）

| 階段 | 範圍 | 交付重點 |
| :--- | :--- | :--- |
| **Phase 1（架構升級）** | Epic 1 + Epic 2 + US-4.1 | 抽離出 **Central Library + Configurable Targets (`config.json`)**、跨 Target Symlink 矩陣開關、遷移工具、Secret 防呆檢查、Web UI 停止掣 + CLI `stop` |
| **Phase 2（外部發現）** | Epic 3（US-3.1, US-3.2, US-3.4） | 「發現技能」分頁：GitHub Repo 掃描揀選安裝、`skills.sh` 搜尋預覽一鍵裝、回收站 |
| **Phase 3（跨生態擴展）** | Epic 3（US-3.3）+ 進階功能 | `ClawHub` 搜尋與兼容性偵測、已裝外部 skill 檢查更新（update check） |
