import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Alert,
  App as AntApp,
  Badge,
  Button,
  Card,
  Col,
  Descriptions,
  Drawer,
  Empty,
  Form,
  Input,
  Layout,
  List,
  Menu,
  Popconfirm,
  Row,
  Segmented,
  Space,
  Statistic,
  Switch,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Typography,
} from "antd";
import {
  AppstoreOutlined,
  BranchesOutlined,
  CheckCircleOutlined,
  CloudDownloadOutlined,
  CompassOutlined,
  CopyOutlined,
  DeleteOutlined,
  ExclamationCircleOutlined,
  FolderOpenOutlined,
  LinkOutlined,
  PlusOutlined,
  PoweroffOutlined,
  ReloadOutlined,
  SearchOutlined,
  SettingOutlined,
  SyncOutlined,
  WarningOutlined,
} from "@ant-design/icons";
import ReactMarkdown from "react-markdown";
import {
  api,
  ConfigResponse,
  GitCommit,
  GitStatus,
  MigrationReport,
  SkillInfo,
  SkillsResponse,
} from "./api";

const { Header, Sider, Content } = Layout;
const { Title, Text, Paragraph } = Typography;

type NavKey = "skills" | "targets" | "git" | "discover";

function stripFrontmatter(md: string): string {
  return md.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");
}

function scopeTag(scope: SkillInfo["scope"], sourceName?: string | null) {
  switch (scope) {
    case "library":
      return <Tag color="cyan">Library</Tag>;
    case "target_local":
      return <Tag color="gold">Local · {sourceName}</Tag>;
    case "builtin":
      return <Tag color="geekblue">Built-in</Tag>;
    case "plugin":
      return <Tag color="purple">Plugin · {sourceName}</Tag>;
    case "workspace":
      return <Tag color="green">Workspace</Tag>;
  }
}

export default function App() {
  const { message } = AntApp.useApp();

  const [nav, setNav] = useState<NavKey>("skills");
  const [loading, setLoading] = useState(false);
  const [serverStopped, setServerStopped] = useState(false);

  const [config, setConfig] = useState<ConfigResponse | null>(null);
  const [skillsData, setSkillsData] = useState<SkillsResponse | null>(null);
  const [gitStatus, setGitStatus] = useState<GitStatus | null>(null);
  const [gitCommits, setGitCommits] = useState<GitCommit[]>([]);

  // Filters
  const [search, setSearch] = useState("");
  const [scopeFilter, setScopeFilter] = useState<string>("all");

  // Detail Drawer
  const [detailOpen, setDetailOpen] = useState(false);
  const [selectedSkill, setSelectedSkill] = useState<SkillInfo | null>(null);

  // Onboarding / Settings inputs
  const [libInput, setLibInput] = useState("");
  const [targetForm] = Form.useForm();
  const [migrationReport, setMigrationReport] = useState<MigrationReport | null>(null);

  // Git UI state
  const [commitMsg, setCommitMsg] = useState("");
  const [gitDiff, setGitDiff] = useState<string | null>(null);
  const [gitBusy, setGitBusy] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [cfg, sk, gt] = await Promise.all([
        api.getConfig(),
        api.getSkills(),
        api.getGitStatus(),
      ]);
      setConfig(cfg);
      setSkillsData(sk);
      setGitStatus(gt.status);
      setGitCommits(gt.commits || []);
      setLibInput((prev) => prev || cfg.library_path || "");
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to load data");
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const filteredSkills = useMemo(() => {
    const list = skillsData?.skills || [];
    const q = search.trim().toLowerCase();
    return list.filter((s) => {
      if (scopeFilter !== "all" && s.scope !== scopeFilter) return false;
      if (q) {
        const hay = `${s.name} ${s.folder_name} ${s.description} ${s.scope} ${s.source_name || ""} ${s.body_preview}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [skillsData, search, scopeFilter]);

  const openSkillDetail = async (skill: SkillInfo) => {
    setSelectedSkill(skill);
    setDetailOpen(true);
    try {
      const full = await api.getSkillDetail(skill.id);
      setSelectedSkill(full);
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to load skill");
    }
  };

  const handleToggleTarget = async (folderName: string, targetId: string, enabled: boolean) => {
    try {
      await api.toggleTargetSkill(targetId, folderName, enabled);
      message.success(`${folderName} ${enabled ? "linked to" : "unlinked from"} ${targetId}`);
      await loadAll();
      if (selectedSkill && selectedSkill.folder_name === folderName) {
        const full = await api.getSkillDetail(selectedSkill.id);
        setSelectedSkill(full);
      }
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Toggle failed");
    }
  };

  const handleSaveLibrary = async (pathVal: string) => {
    if (!pathVal.trim()) {
      message.warning("Please enter a Central Skill Library path");
      return;
    }
    try {
      await api.setLibraryPath(pathVal.trim());
      message.success("Central Skill Library updated");
      await loadAll();
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to save library path");
    }
  };

  const handleAddTarget = async (values: { name: string; path: string }) => {
    try {
      await api.addTarget(values);
      targetForm.resetFields();
      message.success(`Added target: ${values.name}`);
      await loadAll();
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to add target");
    }
  };

  const handleRemoveTarget = async (id: string) => {
    try {
      await api.removeTarget(id);
      message.info(`Removed target: ${id}`);
      await loadAll();
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to remove target");
    }
  };

  const handleInspectMigration = async (targetId: string) => {
    try {
      const rep = await api.inspectMigration(targetId);
      setMigrationReport(rep);
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Migration check failed");
    }
  };

  const handleAdopt = async (targetId: string, folderName: string, overwrite = false) => {
    try {
      const res = await api.adoptSkill(targetId, folderName, overwrite);
      message.success(`${folderName}: ${res.action}`);
      await loadAll();
      if (migrationReport && migrationReport.target === targetId) {
        await handleInspectMigration(targetId);
      }
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Adopt failed");
    }
  };

  const handleGitAction = async (
    fn: () => Promise<{ ok: boolean; output?: string }>,
    fallbackMsg: string
  ) => {
    setGitBusy(true);
    try {
      const res = await fn();
      message.success(res.output || fallbackMsg);
      await loadAll();
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Git operation failed");
    } finally {
      setGitBusy(false);
    }
  };

  const handleShutdown = async () => {
    try {
      await api.shutdownServer();
      setServerStopped(true);
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Shutdown failed");
    }
  };

  if (serverStopped) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          background: "#0b1120",
          padding: 24,
          textAlign: "center",
        }}
      >
        <Card style={{ maxWidth: 460 }}>
          <CheckCircleOutlined style={{ fontSize: 40, color: "#34d399", marginBottom: 12 }} />
          <Title level={3} style={{ marginTop: 0 }}>
            Server Stopped
          </Title>
          <Paragraph type="secondary">
            You can safely close this tab, or run <code>python3 ./agy_skills.py serve</code> to
            start it again.
          </Paragraph>
        </Card>
      </div>
    );
  }

  const secretWarnings = gitStatus?.sensitive_warnings || [];
  const changeCount = gitStatus?.changes?.length || 0;
  const targets = skillsData?.targets || [];

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider
        width={230}
        breakpoint="lg"
        collapsedWidth={64}
        style={{ borderRight: "1px solid #26344b", background: "#0f172a" }}
      >
        <div style={{ padding: "18px 16px", display: "flex", alignItems: "center", gap: 10 }}>
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 8,
              background: "linear-gradient(135deg, #38bdf8, #818cf8)",
              display: "grid",
              placeItems: "center",
              fontWeight: 800,
              color: "#0b1120",
              flexShrink: 0,
            }}
          >
            SM
          </div>
          <div style={{ overflow: "hidden" }}>
            <div style={{ fontWeight: 700, fontSize: 14, whiteSpace: "nowrap" }}>Skill Manager</div>
            <div style={{ fontSize: 11, color: "#94a3b8", whiteSpace: "nowrap" }}>
              Agent-Agnostic Hub
            </div>
          </div>
        </div>

        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[nav]}
          style={{ background: "transparent", borderInlineEnd: 0 }}
          onClick={({ key }) => setNav(key as NavKey)}
          items={[
            {
              key: "skills",
              icon: <AppstoreOutlined />,
              label: `Skills (${skillsData?.counts.total ?? 0})`,
            },
            {
              key: "targets",
              icon: <SettingOutlined />,
              label: `Targets (${targets.length})`,
            },
            {
              key: "git",
              icon: <BranchesOutlined />,
              label: (
                <Space size={6}>
                  <span>Git Sync</span>
                  {secretWarnings.length > 0 ? (
                    <Badge status="error" />
                  ) : changeCount > 0 ? (
                    <Badge count={changeCount} size="small" color="#fbbf24" />
                  ) : null}
                </Space>
              ),
            },
            {
              key: "discover",
              icon: <CompassOutlined />,
              label: "Discover (Phase 2)",
            },
          ]}
        />
      </Sider>

      <Layout>
        <Header
          style={{
            background: "rgba(11, 17, 32, 0.9)",
            borderBottom: "1px solid #26344b",
            padding: "0 24px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <Space>
            <FolderOpenOutlined style={{ color: "#38bdf8" }} />
            <Text type="secondary" style={{ fontSize: 12.5 }}>
              {skillsData?.library_configured
                ? `Library: ${skillsData.library_path}`
                : "Central Skill Library not configured"}
            </Text>
          </Space>

          <Space>
            <Button icon={<ReloadOutlined />} onClick={loadAll} loading={loading}>
              Refresh
            </Button>
            <Popconfirm
              title="Stop local Skill Manager server?"
              okText="Stop"
              okButtonProps={{ danger: true }}
              onConfirm={handleShutdown}
            >
              <Button danger icon={<PoweroffOutlined />}>
                Stop Server
              </Button>
            </Popconfirm>
          </Space>
        </Header>

        <Content style={{ padding: 24, maxWidth: 1440, width: "100%", margin: "0 auto" }}>
          {!skillsData?.library_configured && (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 20 }}
              message="Set your Central Skill Library (Single Source of Truth)"
              description={
                <Space.Compact style={{ width: "100%", maxWidth: 640, marginTop: 8 }}>
                  <Input
                    value={libInput}
                    onChange={(e) => setLibInput(e.target.value)}
                    placeholder="e.g. ~/path/to/your-skills-repo"
                    onPressEnter={() => handleSaveLibrary(libInput)}
                  />
                  <Button type="primary" onClick={() => handleSaveLibrary(libInput)}>
                    Save &amp; Scan
                  </Button>
                </Space.Compact>
              }
            />
          )}

          {nav === "skills" && (
            <>
              <Row gutter={[14, 14]} style={{ marginBottom: 20 }}>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic title="Library" value={skillsData?.counts.library ?? 0} valueStyle={{ color: "#38bdf8" }} />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic title="Targets" value={targets.length} valueStyle={{ color: "#34d399" }} />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic title="Local Unmigrated" value={skillsData?.counts.target_local ?? 0} valueStyle={{ color: "#fbbf24" }} />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic title="Built-in" value={skillsData?.counts.builtin ?? 0} valueStyle={{ color: "#818cf8" }} />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic title="Plugins" value={skillsData?.counts.plugin ?? 0} valueStyle={{ color: "#c084fc" }} />
                  </Card>
                </Col>
              </Row>

              <Space wrap style={{ width: "100%", justifyContent: "space-between", marginBottom: 16 }}>
                <Input
                  allowClear
                  prefix={<SearchOutlined />}
                  placeholder="Search skill name, description, source..."
                  style={{ width: 340 }}
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                <Segmented
                  value={scopeFilter}
                  onChange={(v) => setScopeFilter(String(v))}
                  options={[
                    { label: "All", value: "all" },
                    { label: "Library", value: "library" },
                    { label: "Target Local", value: "target_local" },
                    { label: "Built-in", value: "builtin" },
                    { label: "Plugin", value: "plugin" },
                  ]}
                />
              </Space>

              {filteredSkills.length === 0 ? (
                <Card>
                  <Empty description="No skills matched your filter." />
                </Card>
              ) : (
                <Row gutter={[14, 14]}>
                  {filteredSkills.map((skill) => (
                    <Col xs={24} md={12} xl={8} key={skill.id}>
                      <Card
                        hoverable
                        size="small"
                        onClick={() => openSkillDetail(skill)}
                        style={{ height: "100%", display: "flex", flexDirection: "column" }}
                        styles={{ body: { flex: 1, display: "flex", flexDirection: "column", gap: 10 } }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                          <div>
                            <Text strong style={{ fontSize: 15 }}>
                              {skill.name}
                            </Text>
                            <div>
                              <Text type="secondary" code style={{ fontSize: 11 }}>
                                {skill.folder_name}
                              </Text>
                            </div>
                          </div>
                          <div>{scopeTag(skill.scope, skill.source_name)}</div>
                        </div>

                        <Paragraph
                          type="secondary"
                          ellipsis={{ rows: 2 }}
                          style={{ marginBottom: 0, fontSize: 13, flex: 1 }}
                        >
                          {skill.description}
                        </Paragraph>

                        {skill.scope === "library" && targets.length > 0 && (
                          <Space wrap size={[6, 6]} onClick={(e) => e.stopPropagation()}>
                            {targets.map((t) => {
                              const st = skill.targets?.[t.id]?.state || "unlinked";
                              if (st === "local_dir") {
                                return (
                                  <Tooltip
                                    key={t.id}
                                    title={`Real folder exists in ${t.name}. Click to migrate safely.`}
                                  >
                                    <Tag
                                      color="warning"
                                      icon={<WarningOutlined />}
                                      style={{ cursor: "pointer", margin: 0 }}
                                      onClick={() => {
                                        setNav("targets");
                                        handleInspectMigration(t.id);
                                      }}
                                    >
                                      {t.name} (Local)
                                    </Tag>
                                  </Tooltip>
                                );
                              }
                              const isLinked = st === "linked";
                              return (
                                <Tag
                                  key={t.id}
                                  color={isLinked ? "success" : "default"}
                                  icon={<LinkOutlined />}
                                  style={{ cursor: "pointer", margin: 0 }}
                                  onClick={() => handleToggleTarget(skill.folder_name, t.id, !isLinked)}
                                >
                                  {t.name}
                                </Tag>
                              );
                            })}
                          </Space>
                        )}

                        {skill.scope === "target_local" && skillsData?.library_configured && (
                          <div onClick={(e) => e.stopPropagation()}>
                            <Button
                              size="small"
                              type="dashed"
                              onClick={() =>
                                handleAdopt(skill.source_name || "", skill.folder_name, false)
                              }
                            >
                              Adopt to Library &amp; Symlink
                            </Button>
                          </div>
                        )}

                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            fontSize: 11.5,
                            color: "#64748b",
                            borderTop: "1px solid #26344b",
                            paddingTop: 8,
                          }}
                        >
                          <Space size={4}>
                            {Object.entries(skill.assets || {}).map(([k, files]) => (
                              <Tag key={k} style={{ fontSize: 11, margin: 0 }}>
                                {k} ({files.length})
                              </Tag>
                            ))}
                          </Space>
                          <span>{skill.updated_at}</span>
                        </div>
                      </Card>
                    </Col>
                  ))}
                </Row>
              )}
            </>
          )}

          {nav === "targets" && (
            <Space direction="vertical" size={18} style={{ width: "100%" }}>
              <Card title="Central Skill Library (Single Source of Truth)">
                <Space.Compact style={{ width: "100%", maxWidth: 680 }}>
                  <Input
                    value={libInput}
                    onChange={(e) => setLibInput(e.target.value)}
                    placeholder="~/path/to/your-skills-repo"
                    onPressEnter={() => handleSaveLibrary(libInput)}
                  />
                  <Button type="primary" onClick={() => handleSaveLibrary(libInput)}>
                    Save Path
                  </Button>
                </Space.Compact>
                {config?.config_file && (
                  <div style={{ marginTop: 8 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      Config file: <code>{config.config_file}</code>
                    </Text>
                  </div>
                )}
              </Card>

              <Card title="Configured Agent Targets">
                <Table
                  rowKey="id"
                  pagination={false}
                  dataSource={config?.targets || []}
                  columns={[
                    {
                      title: "Target",
                      dataIndex: "name",
                      render: (name: string, rec) => (
                        <Space>
                          <Text strong>{name}</Text>
                          <Tag>{rec.id}</Tag>
                        </Space>
                      ),
                    },
                    {
                      title: "Path",
                      dataIndex: "path",
                      render: (p: string) => <code>{p}</code>,
                    },
                    {
                      title: "Status",
                      dataIndex: "exists",
                      render: (ok: boolean) =>
                        ok ? <Tag color="success">Detected</Tag> : <Tag color="warning">Missing</Tag>,
                    },
                    {
                      title: "Actions",
                      render: (_: unknown, rec) => (
                        <Space>
                          <Button size="small" onClick={() => handleInspectMigration(rec.id)}>
                            Check Migration
                          </Button>
                          <Popconfirm
                            title={`Remove target "${rec.name}" from config?`}
                            onConfirm={() => handleRemoveTarget(rec.id)}
                          >
                            <Button size="small" danger icon={<DeleteOutlined />} />
                          </Popconfirm>
                        </Space>
                      ),
                    },
                  ]}
                />

                <div style={{ marginTop: 20 }}>
                  <Text strong style={{ display: "block", marginBottom: 8 }}>
                    Add Custom Target
                  </Text>
                  <Form form={targetForm} layout="inline" onFinish={handleAddTarget}>
                    <Form.Item name="name" rules={[{ required: true, message: "Name required" }]}>
                      <Input placeholder="Display name (e.g. Claude Code)" />
                    </Form.Item>
                    <Form.Item name="path" rules={[{ required: true, message: "Path required" }]}>
                      <Input placeholder="Directory path (e.g. ~/.claude/skills)" style={{ width: 280 }} />
                    </Form.Item>
                    <Form.Item>
                      <Button type="primary" htmlType="submit" icon={<PlusOutlined />}>
                        Add Target
                      </Button>
                    </Form.Item>
                  </Form>
                </div>
              </Card>

              {migrationReport && (
                <Card
                  title={`Migration Report — ${migrationReport.target_name}`}
                  extra={
                    <Button size="small" onClick={() => setMigrationReport(null)}>
                      Close
                    </Button>
                  }
                >
                  {migrationReport.has_git && (
                    <Alert
                      type="warning"
                      showIcon
                      style={{ marginBottom: 12 }}
                      message="This target directory contains its own .git folder. Converting skills to symlinks will keep your Central Library as the single source of truth."
                    />
                  )}
                  {migrationReport.items.length === 0 ? (
                    <Alert
                      type="success"
                      showIcon
                      message="All skills in this target are already cleanly symlinked!"
                    />
                  ) : (
                    <List
                      dataSource={migrationReport.items}
                      renderItem={(item) => (
                        <List.Item
                          actions={[
                            <Button
                              key="adopt"
                              size="small"
                              type="primary"
                              onClick={() => handleAdopt(migrationReport.target, item.folder_name, false)}
                            >
                              Convert to Symlink
                            </Button>,
                            item.status === "local_differs" ? (
                              <Button
                                key="overwrite"
                                size="small"
                                onClick={() => handleAdopt(migrationReport.target, item.folder_name, true)}
                              >
                                Overwrite Library &amp; Link
                              </Button>
                            ) : null,
                          ].filter(Boolean)}
                        >
                          <List.Item.Meta
                            title={
                              <Space>
                                <code>{item.folder_name}</code>
                                <Tag color="gold">{item.status}</Tag>
                              </Space>
                            }
                            description={item.diff_summary || item.link_target}
                          />
                        </List.Item>
                      )}
                    />
                  )}
                </Card>
              )}
            </Space>
          )}

          {nav === "git" && (
            <Space direction="vertical" size={16} style={{ width: "100%" }}>
              {secretWarnings.length > 0 && (
                <Alert
                  type="error"
                  showIcon
                  icon={<ExclamationCircleOutlined />}
                  message="Secret Hygiene Protection Triggered"
                  description={
                    <Space direction="vertical" size={8}>
                      <div>
                        Potential secret files detected: <code>{secretWarnings.join(", ")}</code>.
                        Committing is blocked until ignored.
                      </div>
                      <Button
                        danger
                        size="small"
                        onClick={() =>
                          handleGitAction(() => api.gitIgnore(secretWarnings), "Added to .gitignore")
                        }
                      >
                        Add to .gitignore
                      </Button>
                    </Space>
                  }
                />
              )}

              <Card
                title="Central Library Git Repository"
                extra={
                  <Space>
                    <Button
                      loading={gitBusy}
                      icon={<SyncOutlined />}
                      onClick={() => handleGitAction(() => api.gitFetch(), "Fetched origin")}
                    >
                      Fetch
                    </Button>
                    <Button
                      loading={gitBusy}
                      icon={<CloudDownloadOutlined />}
                      onClick={() => handleGitAction(() => api.gitPull(), "Pulled latest changes")}
                    >
                      Pull (--rebase)
                    </Button>
                    <Button
                      onClick={async () => {
                        try {
                          const res = await api.getGitDiff();
                          setGitDiff(res.diff);
                        } catch (err) {
                          message.error(err instanceof Error ? err.message : "Failed to load diff");
                        }
                      }}
                    >
                      View Diff
                    </Button>
                  </Space>
                }
              >
                {!gitStatus?.is_repo ? (
                  <Alert type="warning" showIcon message={gitStatus?.error || "Not a git repository"} />
                ) : (
                  <Space direction="vertical" size={14} style={{ width: "100%" }}>
                    <Descriptions size="small" bordered column={{ xs: 1, sm: 3 }}>
                      <Descriptions.Item label="Branch">
                        <Tag color="cyan">{gitStatus.branch}</Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="Sync">
                        ↑ {gitStatus.ahead ?? 0} / ↓ {gitStatus.behind ?? 0}
                      </Descriptions.Item>
                      <Descriptions.Item label="State">
                        {gitStatus.clean ? (
                          <Tag color="success">Clean</Tag>
                        ) : (
                          <Tag color="gold">{changeCount} changes</Tag>
                        )}
                      </Descriptions.Item>
                    </Descriptions>

                    {(gitStatus.changes || []).length > 0 && (
                      <List
                        size="small"
                        bordered
                        header={<Text strong>Working Tree Changes</Text>}
                        dataSource={gitStatus.changes}
                        renderItem={(ch) => (
                          <List.Item
                            style={{ cursor: "pointer" }}
                            onClick={async () => {
                              const res = await api.getGitDiff(ch.path);
                              setGitDiff(res.diff);
                            }}
                          >
                            <Space>
                              <Tag color="gold">{ch.code}</Tag>
                              <code>{ch.path}</code>
                            </Space>
                          </List.Item>
                        )}
                      />
                    )}

                    {gitDiff !== null && (
                      <div>
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                          <Text strong>Diff Preview</Text>
                          <Button size="small" onClick={() => setGitDiff(null)}>
                            Hide
                          </Button>
                        </div>
                        <pre className="code-block-raw" style={{ maxHeight: 260 }}>
                          {gitDiff}
                        </pre>
                      </div>
                    )}

                    <Space.Compact style={{ width: "100%" }}>
                      <Input
                        value={commitMsg}
                        onChange={(e) => setCommitMsg(e.target.value)}
                        placeholder="Commit message (e.g. chore(skills): sync skills)"
                      />
                      <Button
                        loading={gitBusy}
                        onClick={() => {
                          const msg = commitMsg.trim() || "chore(skills): update skills";
                          handleGitAction(() => api.gitSync(msg, false), "Committed locally");
                          setCommitMsg("");
                        }}
                      >
                        Commit Only
                      </Button>
                      <Button
                        type="primary"
                        loading={gitBusy}
                        onClick={() => {
                          const msg = commitMsg.trim() || "chore(skills): sync skills";
                          handleGitAction(() => api.gitSync(msg, true), "Committed & Pushed");
                          setCommitMsg("");
                        }}
                      >
                        Commit &amp; Push
                      </Button>
                    </Space.Compact>

                    <List
                      size="small"
                      bordered
                      header={<Text strong>Recent Commits</Text>}
                      dataSource={gitCommits}
                      renderItem={(c) => (
                        <List.Item extra={<Text type="secondary">{c.relative_date}</Text>}>
                          <Space>
                            <Tag color="blue">{c.hash}</Tag>
                            <Text>{c.subject}</Text>
                          </Space>
                        </List.Item>
                      )}
                    />
                  </Space>
                )}
              </Card>
            </Space>
          )}

          {nav === "discover" && (
            <Card>
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={
                  <Space direction="vertical" size={4}>
                    <Title level={4} style={{ margin: 0 }}>
                      Discover Hub (Phase 2)
                    </Title>
                    <Text type="secondary">
                      Coming next: browse and selectively install skills from GitHub repositories,
                      skills.sh, and ClawHub directly into your Central Skill Library.
                    </Text>
                  </Space>
                }
              />
            </Card>
          )}
        </Content>
      </Layout>

      <Drawer
        width={620}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        title={
          selectedSkill ? (
            <Space>
              <span>{selectedSkill.name}</span>
              {scopeTag(selectedSkill.scope, selectedSkill.source_name)}
            </Space>
          ) : (
            "Skill Details"
          )
        }
        extra={
          selectedSkill && (
            <Button
              size="small"
              icon={<CopyOutlined />}
              onClick={async () => {
                await navigator.clipboard.writeText(selectedSkill.skill_file);
                message.success("Path copied");
              }}
            >
              Copy Path
            </Button>
          )
        }
      >
        {selectedSkill && (
          <Space direction="vertical" size={16} style={{ width: "100%" }}>
            {selectedSkill.scope === "library" && targets.length > 0 && (
              <Card size="small" title="Target Distribution (Symlinks)">
                <Space direction="vertical" style={{ width: "100%" }}>
                  {targets.map((t) => {
                    const st = selectedSkill.targets?.[t.id]?.state || "unlinked";
                    const isLocal = st === "local_dir";
                    return (
                      <div
                        key={t.id}
                        style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
                      >
                        <Space>
                          <Text strong>{t.name}</Text>
                          <Text type="secondary" code style={{ fontSize: 11 }}>
                            {t.path}
                          </Text>
                        </Space>
                        {isLocal ? (
                          <Tag color="warning">Local Folder (Migrate first)</Tag>
                        ) : (
                          <Switch
                            checked={st === "linked"}
                            checkedChildren="Linked"
                            unCheckedChildren="Off"
                            onChange={(checked) =>
                              handleToggleTarget(selectedSkill.folder_name, t.id, checked)
                            }
                          />
                        )}
                      </div>
                    );
                  })}
                </Space>
              </Card>
            )}

            <Descriptions size="small" bordered column={1}>
              <Descriptions.Item label="File">
                <code>{selectedSkill.skill_file}</code>
              </Descriptions.Item>
              <Descriptions.Item label="Updated">
                {selectedSkill.updated_at} ({(selectedSkill.size_bytes / 1024).toFixed(1)} KB)
              </Descriptions.Item>
              <Descriptions.Item label="Description">{selectedSkill.description}</Descriptions.Item>
            </Descriptions>

            <Tabs
              items={[
                {
                  key: "preview",
                  label: "Preview SKILL.md",
                  children: (
                    <div className="markdown-body">
                      <ReactMarkdown>{stripFrontmatter(selectedSkill.content || "")}</ReactMarkdown>
                    </div>
                  ),
                },
                {
                  key: "raw",
                  label: "Raw Source",
                  children: <pre className="code-block-raw">{selectedSkill.content || ""}</pre>,
                },
              ]}
            />
          </Space>
        )}
      </Drawer>
    </Layout>
  );
}
