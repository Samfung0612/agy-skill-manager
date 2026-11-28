export interface TargetConfig {
  id: string;
  name: string;
  path: string;
  resolved_path?: string;
  exists?: boolean;
  mode: string;
}

export interface TargetEntryState {
  target_name?: string;
  state: "linked" | "unlinked" | "local_dir" | "other_symlink" | "broken_symlink" | "unknown";
  enabled: boolean;
  link_target?: string | null;
}

export interface SkillInfo {
  id: string;
  name: string;
  folder_name: string;
  description: string;
  scope: "library" | "target_local" | "builtin" | "plugin" | "workspace";
  enabled: boolean;
  toggleable: boolean;
  path: string;
  skill_file: string;
  source_name?: string | null;
  assets: Record<string, string[]>;
  warnings: string[];
  updated_at: string;
  size_bytes: number;
  body_preview: string;
  content?: string;
  targets: Record<string, TargetEntryState>;
}

export interface ConfigResponse {
  config_file: string;
  library_path: string;
  resolved_library_path: string;
  library_exists: boolean;
  targets: TargetConfig[];
  detected_targets: Array<TargetConfig & { exists: boolean; resolved_path: string }>;
}

export interface SkillsResponse {
  library_configured: boolean;
  library_path: string;
  workspace: string;
  targets: TargetConfig[];
  counts: {
    total: number;
    library: number;
    target_local: number;
    builtin: number;
    plugin: number;
    workspace: number;
  };
  skills: SkillInfo[];
}

export interface GitStatus {
  is_repo: boolean;
  path: string;
  branch?: string;
  upstream?: string;
  remote_url?: string;
  ahead?: number;
  behind?: number;
  clean?: boolean;
  changes?: Array<{ code: string; raw_code: string; path: string }>;
  sensitive_warnings?: string[];
  error?: string;
}

export interface GitCommit {
  hash: string;
  relative_date: string;
  author: string;
  subject: string;
}

export interface GitStatusResponse {
  status: GitStatus;
  commits: GitCommit[];
}

export interface MigrationReport {
  target: string;
  target_name: string;
  target_path: string;
  has_git: boolean;
  items: Array<{
    folder_name: string;
    status: string;
    diff_summary: string;
    link_target?: string | null;
  }>;
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data as T;
}

export const api = {
  getConfig: () => request<ConfigResponse>("/api/config"),
  setLibraryPath: (library_path: string, create = false) =>
    request<{ ok: boolean; library_path: string; resolved: string }>("/api/config/library", {
      method: "POST",
      body: JSON.stringify({ library_path, create }),
    }),
  addTarget: (payload: { name: string; path: string; id?: string }) =>
    request<{ ok: boolean }>("/api/config/targets", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  removeTarget: (id: string) =>
    request<{ ok: boolean }>(`/api/config/targets/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
  getSkills: () => request<SkillsResponse>("/api/skills"),
  getSkillDetail: (id: string) => request<SkillInfo>(`/api/skills/${encodeURIComponent(id)}`),
  toggleTargetSkill: (targetId: string, folderName: string, enabled: boolean) =>
    request<{ ok: boolean; changed: boolean; state: string }>(
      `/api/targets/${encodeURIComponent(targetId)}/skills/${encodeURIComponent(folderName)}`,
      { method: "POST", body: JSON.stringify({ enabled }) }
    ),
  inspectMigration: (targetId: string) =>
    request<MigrationReport>(`/api/targets/${encodeURIComponent(targetId)}/migration`),
  adoptSkill: (targetId: string, folderName: string, overwriteLibrary = false) =>
    request<{ ok: boolean; action: string }>(`/api/targets/${encodeURIComponent(targetId)}/adopt`, {
      method: "POST",
      body: JSON.stringify({ folder_name: folderName, overwrite_library: overwriteLibrary }),
    }),
  getGitStatus: () => request<GitStatusResponse>("/api/git/status"),
  getGitDiff: (filepath?: string) =>
    request<{ diff: string }>(`/api/git/diff${filepath ? `?path=${encodeURIComponent(filepath)}` : ""}`),
  gitFetch: () => request<{ ok: boolean; output: string }>("/api/git/fetch", { method: "POST", body: "{}" }),
  gitPull: () => request<{ ok: boolean; output: string }>("/api/git/pull", { method: "POST", body: "{}" }),
  gitIgnore: (paths: string[]) =>
    request<{ ok: boolean; added: string[] }>("/api/git/gitignore", {
      method: "POST",
      body: JSON.stringify({ paths }),
    }),
  gitSync: (message: string, push: boolean) =>
    request<{ ok: boolean; output: string }>("/api/git/sync", {
      method: "POST",
      body: JSON.stringify({ message, push }),
    }),
  shutdownServer: () =>
    request<{ ok: boolean }>("/api/server/shutdown", { method: "POST", body: "{}" }),
};
