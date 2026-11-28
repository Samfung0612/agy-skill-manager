# Universal Agent Skill Manager

A lightweight, **agent-agnostic** skill manager (CLI + Local Web UI) built with zero Python runtime dependencies (Python 3.9+ standard library).

Manage all of your AI agent skills in a single **Central Skill Library** (Git repository) and distribute them to any AI coding agent or harness (Antigravity, Codex, DeepSeek Harness, Claude Code, Cursor, Windsurf, or any custom directory) via **symlinks**—so toggling skills per agent **never dirties your Git repository**.

> See [docs/USER_STORIES.md](./docs/USER_STORIES.md) for the full product specification and roadmap.

## Features

- **Agent-Agnostic Target Management**: Auto-detects common agent skill directories or lets you register any custom target path. All user-specific paths live outside the repo in `~/.config/skill-manager/config.json` (respects `XDG_CONFIG_HOME`, `SKILL_MANAGER_CONFIG`, and `SKILL_LIBRARY_DIR`).
- **Cross-Target Symlink Matrix**: Enable or disable any library skill independently per agent target via symlinks (`ln -s` / `unlink`) without modifying the central library or polluting Git history.
- **Safe Migration & Adoption**: Inspect existing target directories for real folders or broken symlinks and safely adopt/convert them to symlinks without risking data loss.
- **Git Sync with Secret Hygiene**: View status, diffs, and commit history, and pull/commit/push directly from the CLI or Web UI. Automatically detects sensitive files (`.env`, `.secret`, `*.key`, etc.), blocks accidental commits, and offers one-click `.gitignore` updates.
- **Clean Server Lifecycle**: Start the local Web UI with `serve` and stop it gracefully via the Web UI **Stop Server** button or `stop` CLI command.

## Architecture

```text
Central Skill Library (Git Repo — Single Source of Truth)
  ├── skill-a/SKILL.md
  └── skill-b/SKILL.md
          │
          ├── symlink ──► Antigravity (~/.gemini/config/skills)
          ├── symlink ──► Codex (~/.codex/skills)
          ├── symlink ──► DeepSeek Harness (~/.dsh/skills)
          └── symlink ──► Any Custom Agent Target
```

## Quick Start

```bash
git clone <your-repo-url>
cd agy-skill-manager
```

### 1. Build & Launch the Web UI (React + Ant Design)

```bash
# Build the React + Ant Design frontend (Node.js 20+ required)
cd frontend && npm install && npm run build && cd ..

# Start the local server (serves web/dist automatically; falls back to web/index.html if unbuilt)
python3 ./agy_skills.py serve
```

Opens at `http://127.0.0.1:8765`. On first run, use the onboarding banner at the top of the dashboard to point to your Central Skill Library folder.

For frontend hot-reload development:

```bash
# Terminal 1: Python API server
python3 ./agy_skills.py serve --no-open

# Terminal 2: Vite dev server (proxies /api/* to 127.0.0.1:8765)
cd frontend && npm run dev
```

To stop the server, click **Stop Server** in the top-right corner of the Web UI, or run:

```bash
python3 ./agy_skills.py stop
```

### 2. CLI Usage

```bash
# Configure your Central Skill Library
python3 ./agy_skills.py config set-library ~/path/to/your-skills-repo
python3 ./agy_skills.py config show

# Detect and manage Agent Targets
python3 ./agy_skills.py targets detect
python3 ./agy_skills.py targets list
python3 ./agy_skills.py targets add "Claude Code" ~/.claude/skills
python3 ./agy_skills.py targets migrate antigravity

# Browse and inspect skills
python3 ./agy_skills.py list
python3 ./agy_skills.py list --scope library -s keyword
python3 ./agy_skills.py show <skill-name> --full

# Enable / disable skills per target (pure symlink, zero Git noise)
python3 ./agy_skills.py enable <skill-name> --target antigravity
python3 ./agy_skills.py disable <skill-name> --target antigravity

# Git sync (with built-in secret-hygiene checks)
python3 ./agy_skills.py git status
python3 ./agy_skills.py git ignore .env
python3 ./agy_skills.py git pull
python3 ./agy_skills.py git sync -m "chore(skills): sync skills"

# Server status & stop
python3 ./agy_skills.py status
python3 ./agy_skills.py stop
```

### 3. Optional Shell Alias

Add an alias to `~/.zshrc` or `~/.bashrc`:

```zsh
alias agy-skills="python3 /path/to/agy-skill-manager/agy_skills.py"
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## Roadmap

- **Phase 1 (Current)**: Central Library, configurable Agent Targets, symlink matrix, safe migration, Git sync + secret hygiene, graceful server stop.
- **Phase 2**: React + Ant Design frontend upgrade, Discovery Hub (GitHub repo selector, `skills.sh` search & install), and soft-delete Trash.
- **Phase 3**: `ClawHub` browsing with compatibility indicators and update checks for installed external skills.
