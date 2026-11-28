import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { Locale } from "antd/es/locale";
import enUS from "antd/locale/en_US";
import zhHK from "antd/locale/zh_HK";
import zhCN from "antd/locale/zh_CN";

export type LangCode = "en" | "zh-HK" | "zh-CN";

const STORAGE_KEY = "skill-manager-lang";

const en = {
  "app.title": "Skill Manager",
  "app.subtitle": "Agent-Agnostic Hub",
  "nav.skills": "Skills",
  "nav.targets": "Targets",
  "nav.git": "Git Sync",
  "nav.discover": "Discover (Phase 2)",
  "header.library": "Library: {path}",
  "header.libraryUnset": "Central Skill Library not configured",
  "header.refresh": "Refresh",
  "header.stopServer": "Stop Server",
  "header.stopConfirm": "Stop local Skill Manager server?",
  "header.stopOk": "Stop",
  "stopped.title": "Server Stopped",
  "stopped.desc": "You can safely close this tab, or run python3 ./agy_skills.py serve to start it again.",
  "onboarding.title": "Set your Central Skill Library (Single Source of Truth)",
  "onboarding.placeholder": "e.g. ~/path/to/your-skills-repo",
  "onboarding.save": "Save & Scan",
  "stats.library": "Library",
  "stats.targets": "Targets",
  "stats.localUnmigrated": "Local Unmigrated",
  "stats.builtin": "Built-in",
  "stats.plugins": "Plugins",
  "skills.searchPlaceholder": "Search skill name, description, source...",
  "skills.filter.all": "All",
  "skills.filter.library": "Library",
  "skills.filter.target_local": "Target Local",
  "skills.filter.builtin": "Built-in",
  "skills.filter.plugin": "Plugin",
  "skills.empty": "No skills matched your filter.",
  "skills.localTooltip": "Real folder exists in {target}. Click to migrate safely.",
  "skills.localBadge": "{target} (Local)",
  "skills.adoptBtn": "Adopt to Library & Symlink",
  "scope.library": "Library",
  "scope.local": "Local · {source}",
  "scope.builtin": "Built-in",
  "scope.plugin": "Plugin · {source}",
  "scope.workspace": "Workspace",
  "targets.libraryCard": "Central Skill Library (Single Source of Truth)",
  "targets.savePath": "Save Path",
  "targets.configFile": "Config file:",
  "targets.configuredCard": "Configured Agent Targets",
  "targets.col.target": "Target",
  "targets.col.path": "Path",
  "targets.col.status": "Status",
  "targets.col.actions": "Actions",
  "targets.status.detected": "Detected",
  "targets.status.missing": "Missing",
  "targets.checkMigration": "Check Migration",
  "targets.removeConfirm": 'Remove target "{name}" from config?',
  "targets.addTitle": "Add Custom Target",
  "targets.addNamePlaceholder": "Display name (e.g. Claude Code)",
  "targets.addPathPlaceholder": "Directory path (e.g. ~/.claude/skills)",
  "targets.addBtn": "Add Target",
  "targets.nameRequired": "Name required",
  "targets.pathRequired": "Path required",
  "migration.title": "Migration Report — {target}",
  "migration.close": "Close",
  "migration.hasGitWarn":
    "This target directory contains its own .git folder. Converting skills to symlinks keeps your Central Library as the single source of truth.",
  "migration.allClean": "All skills in this target are already cleanly symlinked!",
  "migration.convertBtn": "Convert to Symlink",
  "migration.overwriteBtn": "Overwrite Library & Link",
  "git.secretTitle": "Secret Hygiene Protection Triggered",
  "git.secretDesc": "Potential secret files detected: {files}. Committing is blocked until ignored.",
  "git.addGitignore": "Add to .gitignore",
  "git.cardTitle": "Central Library Git Repository",
  "git.fetch": "Fetch",
  "git.pull": "Pull (--rebase)",
  "git.viewDiff": "View Diff",
  "git.notRepo": "Not a git repository",
  "git.branch": "Branch",
  "git.sync": "Sync",
  "git.state": "State",
  "git.clean": "Clean",
  "git.changesCount": "{count} changes",
  "git.workingTree": "Working Tree Changes",
  "git.diffPreview": "Diff Preview",
  "git.hide": "Hide",
  "git.commitPlaceholder": "Commit message (e.g. chore(skills): sync skills)",
  "git.commitOnly": "Commit Only",
  "git.commitPush": "Commit & Push",
  "git.recentCommits": "Recent Commits",
  "discover.title": "Discover Hub (Phase 2)",
  "discover.desc":
    "Coming next: browse and selectively install skills from GitHub repositories, skills.sh, and ClawHub directly into your Central Skill Library.",
  "drawer.titleFallback": "Skill Details",
  "drawer.copyPath": "Copy Path",
  "drawer.copied": "Path copied",
  "drawer.targetDist": "Target Distribution (Symlinks)",
  "drawer.localMigrate": "Local Folder (Migrate first)",
  "drawer.linked": "Linked",
  "drawer.off": "Off",
  "drawer.file": "File",
  "drawer.updated": "Updated",
  "drawer.description": "Description",
  "drawer.tabPreview": "Preview SKILL.md",
  "drawer.tabRaw": "Raw Source",
  "msg.loadFailed": "Failed to load data",
  "msg.linked": "{skill} linked to {target}",
  "msg.unlinked": "{skill} unlinked from {target}",
  "msg.enterLibrary": "Please enter a Central Skill Library path",
  "msg.librarySaved": "Central Skill Library updated",
  "msg.targetAdded": "Added target: {name}",
  "msg.targetRemoved": "Removed target: {id}",
  "msg.fetched": "Fetched origin",
  "msg.pulled": "Pulled latest changes",
  "msg.ignored": "Added to .gitignore",
  "msg.committed": "Committed locally",
  "msg.pushed": "Committed & Pushed",
} as const;

export type MessageKey = keyof typeof en;

const zhHKDict: Record<MessageKey, string> = {
  "app.title": "Skill Manager",
  "app.subtitle": "跨 Agent 技能管理中心",
  "nav.skills": "技能列表",
  "nav.targets": "目標與遷移",
  "nav.git": "Git 同步",
  "nav.discover": "發現技能 (Phase 2)",
  "header.library": "中央庫：{path}",
  "header.libraryUnset": "尚未設定中央 Skill Library",
  "header.refresh": "重新整理",
  "header.stopServer": "停止 Server",
  "header.stopConfirm": "確定要停止本機 Skill Manager Server？",
  "header.stopOk": "停止",
  "stopped.title": "Server 已安全停止",
  "stopped.desc": "你可以關閉此分頁，或重新執行 python3 ./agy_skills.py serve 再次啟動。",
  "onboarding.title": "先設定你嘅中央 Skill Library（唯一真相來源）",
  "onboarding.placeholder": "例如 ~/path/to/your-skills-repo",
  "onboarding.save": "儲存並掃描",
  "stats.library": "中央庫",
  "stats.targets": "已連 Targets",
  "stats.localUnmigrated": "本機未遷移",
  "stats.builtin": "Built-in",
  "stats.plugins": "Plugins",
  "skills.searchPlaceholder": "搜尋 skill 名稱、描述、來源...",
  "skills.filter.all": "全部",
  "skills.filter.library": "中央庫",
  "skills.filter.target_local": "Target 本機",
  "skills.filter.builtin": "Built-in",
  "skills.filter.plugin": "Plugin",
  "skills.empty": "搵唔到符合條件嘅 Skill。",
  "skills.localTooltip": "{target} 存在實體資料夾，點擊前往安全遷移。",
  "skills.localBadge": "{target} (本機)",
  "skills.adoptBtn": "匯入中央庫並轉 Symlink",
  "scope.library": "中央庫",
  "scope.local": "本機 · {source}",
  "scope.builtin": "Built-in",
  "scope.plugin": "Plugin · {source}",
  "scope.workspace": "Workspace",
  "targets.libraryCard": "中央 Skill Library（Single Source of Truth）",
  "targets.savePath": "儲存路徑",
  "targets.configFile": "設定檔：",
  "targets.configuredCard": "已設定嘅 Agent Targets",
  "targets.col.target": "Target",
  "targets.col.path": "路徑",
  "targets.col.status": "狀態",
  "targets.col.actions": "操作",
  "targets.status.detected": "已偵測",
  "targets.status.missing": "不存在",
  "targets.checkMigration": "檢查遷移",
  "targets.removeConfirm": "確定要從設定移除「{name}」？",
  "targets.addTitle": "新增自訂 Target",
  "targets.addNamePlaceholder": "顯示名稱（例如 Claude Code）",
  "targets.addPathPlaceholder": "目錄路徑（例如 ~/.claude/skills）",
  "targets.addBtn": "新增 Target",
  "targets.nameRequired": "請輸入名稱",
  "targets.pathRequired": "請輸入路徑",
  "migration.title": "遷移報告 — {target}",
  "migration.close": "關閉",
  "migration.hasGitWarn":
    "此 Target 目錄本身帶有 .git 資料夾。轉換成 Symlink 後，所有版本管理會統一由中央 Library 負責。",
  "migration.allClean": "此 Target 內所有 skills 均已轉為乾淨 Symlink！",
  "migration.convertBtn": "轉為 Symlink",
  "migration.overwriteBtn": "覆寫中央庫並連結",
  "git.secretTitle": "觸發敏感檔案保護（Secret Hygiene）",
  "git.secretDesc": "偵測到疑似敏感檔案：{files}。加入 .gitignore 前已暫停提交。",
  "git.addGitignore": "一鍵加入 .gitignore",
  "git.cardTitle": "中央庫 Git 倉庫",
  "git.fetch": "Fetch",
  "git.pull": "Pull (--rebase)",
  "git.viewDiff": "睇 Diff",
  "git.notRepo": "並非 Git 倉庫",
  "git.branch": "分支",
  "git.sync": "同步",
  "git.state": "狀態",
  "git.clean": "乾淨",
  "git.changesCount": "{count} 項變更",
  "git.workingTree": "工作區變更",
  "git.diffPreview": "Diff 預覽",
  "git.hide": "收起",
  "git.commitPlaceholder": "提交訊息（例如 chore(skills): sync skills）",
  "git.commitOnly": "只 Commit",
  "git.commitPush": "Commit & Push",
  "git.recentCommits": "最近 Commit 紀錄",
  "discover.title": "發現技能中心（Phase 2）",
  "discover.desc":
    "即將推出：直接瀏覽並揀選安裝來自 GitHub 倉庫、skills.sh 同 ClawHub 嘅技能到中央庫。",
  "drawer.titleFallback": "Skill 詳情",
  "drawer.copyPath": "複製路徑",
  "drawer.copied": "已複製路徑",
  "drawer.targetDist": "各 Agent 分發狀態（Symlinks）",
  "drawer.localMigrate": "實體資料夾（請先遷移）",
  "drawer.linked": "已連結",
  "drawer.off": "停用",
  "drawer.file": "檔案",
  "drawer.updated": "更新時間",
  "drawer.description": "描述",
  "drawer.tabPreview": "預覽 SKILL.md",
  "drawer.tabRaw": "原始碼",
  "msg.loadFailed": "載入資料失敗",
  "msg.linked": "{skill} 已於 {target} 啟用 (symlink)",
  "msg.unlinked": "{skill} 已於 {target} 停用 (unlink)",
  "msg.enterLibrary": "請輸入中央 Skill Library 路徑",
  "msg.librarySaved": "已更新中央 Skill Library",
  "msg.targetAdded": "已新增 Target：{name}",
  "msg.targetRemoved": "已移除 Target：{id}",
  "msg.fetched": "Fetch 完成",
  "msg.pulled": "Pull 完成",
  "msg.ignored": "已加入 .gitignore",
  "msg.committed": "已完成本機 Commit",
  "msg.pushed": "已完成 Commit & Push",
};

const zhCNDict: Record<MessageKey, string> = {
  "app.title": "Skill Manager",
  "app.subtitle": "跨 Agent 技能管理中心",
  "nav.skills": "技能列表",
  "nav.targets": "目标与迁移",
  "nav.git": "Git 同步",
  "nav.discover": "发现技能 (Phase 2)",
  "header.library": "中央库：{path}",
  "header.libraryUnset": "尚未配置中央 Skill Library",
  "header.refresh": "刷新",
  "header.stopServer": "停止服务",
  "header.stopConfirm": "确定要停止本地 Skill Manager 服务？",
  "header.stopOk": "停止",
  "stopped.title": "服务已安全停止",
  "stopped.desc": "您可以关闭此标签页，或重新运行 python3 ./agy_skills.py serve 再次启动。",
  "onboarding.title": "先配置您的中央 Skill Library（唯一数据源）",
  "onboarding.placeholder": "例如 ~/path/to/your-skills-repo",
  "onboarding.save": "保存并扫描",
  "stats.library": "中央库",
  "stats.targets": "已连接目标",
  "stats.localUnmigrated": "本地未迁移",
  "stats.builtin": "内置",
  "stats.plugins": "插件",
  "skills.searchPlaceholder": "搜索技能名称、描述、来源...",
  "skills.filter.all": "全部",
  "skills.filter.library": "中央库",
  "skills.filter.target_local": "目标本地",
  "skills.filter.builtin": "内置",
  "skills.filter.plugin": "插件",
  "skills.empty": "未找到匹配的技能。",
  "skills.localTooltip": "{target} 存在实体目录，点击前往安全迁移。",
  "skills.localBadge": "{target} (本地)",
  "skills.adoptBtn": "导入中央库并转为软链",
  "scope.library": "中央库",
  "scope.local": "本地 · {source}",
  "scope.builtin": "内置",
  "scope.plugin": "插件 · {source}",
  "scope.workspace": "工作区",
  "targets.libraryCard": "中央 Skill Library（Single Source of Truth）",
  "targets.savePath": "保存路径",
  "targets.configFile": "配置文件：",
  "targets.configuredCard": "已配置的 Agent 目标",
  "targets.col.target": "目标",
  "targets.col.path": "路径",
  "targets.col.status": "状态",
  "targets.col.actions": "操作",
  "targets.status.detected": "已检测",
  "targets.status.missing": "不存在",
  "targets.checkMigration": "检查迁移",
  "targets.removeConfirm": "确定从配置中移除「{name}」？",
  "targets.addTitle": "添加自定义目标",
  "targets.addNamePlaceholder": "显示名称（例如 Claude Code）",
  "targets.addPathPlaceholder": "目录路径（例如 ~/.claude/skills）",
  "targets.addBtn": "添加目标",
  "targets.nameRequired": "请输入名称",
  "targets.pathRequired": "请输入路径",
  "migration.title": "迁移报告 — {target}",
  "migration.close": "关闭",
  "migration.hasGitWarn":
    "该目标目录包含独立的 .git 文件夹。转为软链接后，将统一由中央库进行版本管理。",
  "migration.allClean": "该目标下的所有技能均已转为干净的软链接！",
  "migration.convertBtn": "转为软链",
  "migration.overwriteBtn": "覆盖中央库并链接",
  "git.secretTitle": "触发敏感文件保护（Secret Hygiene）",
  "git.secretDesc": "检测到疑似敏感文件：{files}。加入 .gitignore 前已阻止提交。",
  "git.addGitignore": "一键加入 .gitignore",
  "git.cardTitle": "中央库 Git 仓库",
  "git.fetch": "Fetch",
  "git.pull": "Pull (--rebase)",
  "git.viewDiff": "查看 Diff",
  "git.notRepo": "非 Git 仓库",
  "git.branch": "分支",
  "git.sync": "同步",
  "git.state": "状态",
  "git.clean": "干净",
  "git.changesCount": "{count} 项变更",
  "git.workingTree": "工作区变更",
  "git.diffPreview": "Diff 预览",
  "git.hide": "收起",
  "git.commitPlaceholder": "提交信息（例如 chore(skills): sync skills）",
  "git.commitOnly": "仅 Commit",
  "git.commitPush": "Commit & Push",
  "git.recentCommits": "最近提交记录",
  "discover.title": "发现技能中心（Phase 2）",
  "discover.desc":
    "即将推出：直接浏览并选择安装来自 GitHub 仓库、skills.sh 和 ClawHub 的技能到中央库。",
  "drawer.titleFallback": "技能详情",
  "drawer.copyPath": "复制路径",
  "drawer.copied": "已复制路径",
  "drawer.targetDist": "各 Agent 分发状态（软链接）",
  "drawer.localMigrate": "实体目录（请先迁移）",
  "drawer.linked": "已启用",
  "drawer.off": "停用",
  "drawer.file": "文件",
  "drawer.updated": "更新时间",
  "drawer.description": "描述",
  "drawer.tabPreview": "预览 SKILL.md",
  "drawer.tabRaw": "源码",
  "msg.loadFailed": "加载数据失败",
  "msg.linked": "{skill} 已在 {target} 启用",
  "msg.unlinked": "{skill} 已在 {target} 停用",
  "msg.enterLibrary": "请输入中央 Skill Library 路径",
  "msg.librarySaved": "已更新中央 Skill Library",
  "msg.targetAdded": "已添加目标：{name}",
  "msg.targetRemoved": "已移除目标：{id}",
  "msg.fetched": "Fetch 完成",
  "msg.pulled": "Pull 完成",
  "msg.ignored": "已加入 .gitignore",
  "msg.committed": "已完成本地提交",
  "msg.pushed": "已完成提交并推送",
};

const DICTS: Record<LangCode, Record<MessageKey, string>> = {
  en,
  "zh-HK": zhHKDict,
  "zh-CN": zhCNDict,
};

const ANTD_LOCALES: Record<LangCode, Locale> = {
  en: enUS,
  "zh-HK": zhHK,
  "zh-CN": zhCN,
};

function detectInitialLang(): LangCode {
  try {
    const saved = localStorage.getItem(STORAGE_KEY) as LangCode | null;
    if (saved && saved in DICTS) return saved;
  } catch {
    // ignore storage errors
  }
  const nav = (navigator.language || "en").toLowerCase();
  if (nav.startsWith("zh-hk") || nav.startsWith("zh-tw") || nav.startsWith("zh-hant")) {
    return "zh-HK";
  }
  if (nav.startsWith("zh")) {
    return "zh-CN";
  }
  return "en";
}

interface I18nContextValue {
  lang: LangCode;
  setLang: (lang: LangCode) => void;
  antdLocale: Locale;
  t: (key: MessageKey, vars?: Record<string, string | number>) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<LangCode>(detectInitialLang);

  const setLang = (next: LangCode) => {
    setLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const value = useMemo<I18nContextValue>(() => {
    const dict = DICTS[lang] || en;
    return {
      lang,
      setLang,
      antdLocale: ANTD_LOCALES[lang] || enUS,
      t: (key, vars) => {
        let str = dict[key] ?? en[key] ?? key;
        if (vars) {
          for (const [k, v] of Object.entries(vars)) {
            str = str.replace(new RegExp(`\\{${k}\\}`, "g"), String(v));
          }
        }
        return str;
      },
    };
  }, [lang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}
