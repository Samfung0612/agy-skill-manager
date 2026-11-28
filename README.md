# Antigravity Skill Manager (`agy-skills`)

零依賴（Python 3.9+ 標準庫）嘅 Agent Skill 管理工具，同時提供 **CLI** 同 **本機 Web UI**。

## 功能

- **跨 Scope 瀏覽與搜尋**：自動掃描
  - **Global**：`~/.gemini/config/skills/`（可用 `AGY_SKILLS_DIR` 環境變數覆寫）
  - **Built-in**：`~/.gemini/antigravity/builtin/skills/`
  - **Plugin**：`~/.gemini/config/plugins/*/skills/`
  - **Workspace**：任何專案底下嘅 `.agents/skills/`（亦支援 `.agent/`、`_agents/`、`_agent/`）
- **安全開關（Enable / Disable）**：
  - 針對 Global 同 Workspace skills，以 `SKILL.md` ↔ `SKILL.md.disabled` 切換。
  - 保留所有 `scripts/`、`references/` 檔案，Built-in 同 Plugin skills 維持唯讀保護。
- **Git 同步管理**：直接管理 Skills 目錄嘅 Git 狀態（`status`、`diff`、`fetch`、`pull --rebase`、`commit & push`、`log`）。

> 註：目前正準備升級為完全 **Agent-Agnostic（中央 Skill Library + 通用 Target Symlink）** 架構，詳見 [docs/USER_STORIES.md](./docs/USER_STORIES.md)。

## 快速開始

先 clone 並進入專案目錄：

```bash
git clone <your-repo-url>
cd agy-skill-manager
```

### 1. 啟動 Web UI

```bash
python3 ./agy_skills.py serve
```

預設會喺 `http://127.0.0.1:8765` 開啟。如果要同時掃描某個 workspace：

```bash
python3 ./agy_skills.py -w /path/to/your/project serve
```

### 2. CLI 常用指令

```bash
# 列出所有 skills
python3 ./agy_skills.py list

# 按 scope 或關鍵字篩選
python3 ./agy_skills.py list --scope global
python3 ./agy_skills.py list -s keyword

# 睇某個 skill 詳情（加 --full 睇成篇 SKILL.md）
python3 ./agy_skills.py show <skill-name> --full

# 停用 / 啟用 / 切換 skill
python3 ./agy_skills.py disable <skill-name>
python3 ./agy_skills.py enable <skill-name>
python3 ./agy_skills.py toggle <skill-name>

# Git 同步
python3 ./agy_skills.py git status
python3 ./agy_skills.py git pull
python3 ./agy_skills.py git sync -m "chore(skills): update"
```

### 3. 設定 `agy-skills` 快捷指令（可選）

喺 `~/.zshrc` 或 `~/.bashrc` 加一行 alias：

```zsh
alias agy-skills="python3 /path/to/agy-skill-manager/agy_skills.py"
```

然後執行 `source ~/.zshrc`。

## 執行測試

```bash
python3 -m unittest discover -s tests -v
```
