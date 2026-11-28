# Universal Agent Skill Manager

零依賴（Python 3.9+ 標準庫）、**Agent-Agnostic（唔綁死單一 Agent）** 嘅本機 Skill 管理工具，同時提供 **Web UI** 同 **CLI**。

以單一 **中央 Skill Library（Git 倉庫）** 作為唯一真相來源，透過 **Symlink** 獨立分發到任何 AI Agent / Harness（Antigravity、Codex、DeepSeek Harness、Claude Code、Cursor 或任何自訂目錄）——喺任何 Agent 開關 skill 都**完全唔會污染 Git**。

> 產品規格與路線圖見 [docs/USER_STORIES.md](./docs/USER_STORIES.md)。

## 核心功能（Phase 1）

- **零 Hardcode 路徑**：所有本機路徑存於 `~/.config/skill-manager/config.json`（支援 `XDG_CONFIG_HOME` / `SKILL_MANAGER_CONFIG` / `SKILL_LIBRARY_DIR` 覆寫）。
- **通用 Target 矩陣開關**：自動偵測或自訂任意 Agent Target，透過 Symlink 獨立控制每個 Skill 嘅啟用狀態。
- **安全遷移（Migrate / Adopt）**：偵測 Target 內嘅實體資料夾，一鍵比對並安全轉換成 Symlink（絕不誤刪實體檔）。
- **Git 同步 + Secret Hygiene 防護**：自動偵測 `.env`、`.secret`、`*.key` 等疑似敏感檔並攔截 commit，支援一鍵加入 `.gitignore`。
- **優雅啟停**：Web UI 右上角內置「停止 Server」掣，CLI 支援 `serve`、`stop`、`status`。

## 快速開始

```bash
git clone <your-repo-url>
cd agy-skill-manager
```

### 1. 啟動 Web UI（含首次設定精靈）

```bash
python3 ./agy_skills.py serve
```

預設開啟 `http://127.0.0.1:8765`。首次使用時直接喺畫面頂部輸入你嘅中央 Skill Library 路徑即可。

停止 Server：直接喺 Web UI 右上角撳 **「停止 Server」**，或者喺 terminal 執行：

```bash
python3 ./agy_skills.py stop
```

### 2. CLI 常用指令

```bash
# 設定中央 Skill Library
python3 ./agy_skills.py config set-library ~/path/to/your-skills-repo
python3 ./agy_skills.py config show

# 偵測同管理 Agent Targets
python3 ./agy_skills.py targets detect
python3 ./agy_skills.py targets list
python3 ./agy_skills.py targets add "Claude Code" ~/.claude/skills
python3 ./agy_skills.py targets migrate antigravity

# 瀏覽同搜尋 Skills
python3 ./agy_skills.py list
python3 ./agy_skills.py list --scope library -s keyword
python3 ./agy_skills.py show <skill-name> --full

# 跨 Target 開關（純 Symlink，唔會 dirty Git）
python3 ./agy_skills.py enable <skill-name> --target antigravity
python3 ./agy_skills.py disable <skill-name> --target antigravity

# 中央庫 Git 同步（內置 Secret 防呆）
python3 ./agy_skills.py git status
python3 ./agy_skills.py git ignore .env
python3 ./agy_skills.py git pull
python3 ./agy_skills.py git sync -m "chore(skills): sync skills"
```

### 3. 執行測試

```bash
python3 -m unittest discover -s tests -v
```
