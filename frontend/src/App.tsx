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
  Select,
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
  GlobalOutlined,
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
import { LangCode, useI18n } from "./i18n";

const { Header, Sider, Content } = Layout;
const { Title, Text, Paragraph } = Typography;

type NavKey = "skills" | "targets" | "git" | "discover";

function stripFrontmatter(md: string): string {
  return md.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");
}

export default function App() {
  const { message } = AntApp.useApp();
  const { lang, setLang, t } = useI18n();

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

  const renderScopeTag = (scope: SkillInfo["scope"], sourceName?: string | null) => {
    switch (scope) {
      case "library":
        return <Tag color="cyan">{t("scope.library")}</Tag>;
      case "target_local":
        return <Tag color="gold">{t("scope.local", { source: sourceName || "" })}</Tag>;
      case "builtin":
        return <Tag color="geekblue">{t("scope.builtin")}</Tag>;
      case "plugin":
        return <Tag color="purple">{t("scope.plugin", { source: sourceName || "" })}</Tag>;
      case "workspace":
        return <Tag color="green">{t("scope.workspace")}</Tag>;
    }
  };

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
      message.error(err instanceof Error ? err.message : t("msg.loadFailed"));
    } finally {
      setLoading(false);
    }
  }, [message, t]);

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
      message.error(err instanceof Error ? err.message : t("msg.loadFailed"));
    }
  };

  const handleToggleTarget = async (folderName: string, targetId: string, enabled: boolean) => {
    try {
      await api.toggleTargetSkill(targetId, folderName, enabled);
      message.success(
        enabled
          ? t("msg.linked", { skill: folderName, target: targetId })
          : t("msg.unlinked", { skill: folderName, target: targetId })
      );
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
      message.warning(t("msg.enterLibrary"));
      return;
    }
    try {
      await api.setLibraryPath(pathVal.trim());
      message.success(t("msg.librarySaved"));
      await loadAll();
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to save library path");
    }
  };

  const handleAddTarget = async (values: { name: string; path: string }) => {
    try {
      await api.addTarget(values);
      targetForm.resetFields();
      message.success(t("msg.targetAdded", { name: values.name }));
      await loadAll();
    } catch (err) {
      message.error(err instanceof Error ? err.message : "Failed to add target");
    }
  };

  const handleRemoveTarget = async (id: string) => {
    try {
      await api.removeTarget(id);
      message.info(t("msg.targetRemoved", { id }));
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
            {t("stopped.title")}
          </Title>
          <Paragraph type="secondary">{t("stopped.desc")}</Paragraph>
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
        width={235}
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
            <div style={{ fontWeight: 700, fontSize: 14, whiteSpace: "nowrap" }}>
              {t("app.title")}
            </div>
            <div style={{ fontSize: 11, color: "#94a3b8", whiteSpace: "nowrap" }}>
              {t("app.subtitle")}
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
              label: `${t("nav.skills")} (${skillsData?.counts.total ?? 0})`,
            },
            {
              key: "targets",
              icon: <SettingOutlined />,
              label: `${t("nav.targets")} (${targets.length})`,
            },
            {
              key: "git",
              icon: <BranchesOutlined />,
              label: (
                <Space size={6}>
                  <span>{t("nav.git")}</span>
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
              label: t("nav.discover"),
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
                ? t("header.library", { path: skillsData.library_path })
                : t("header.libraryUnset")}
            </Text>
          </Space>

          <Space>
            <Select<LangCode>
              size="middle"
              value={lang}
              onChange={(v) => setLang(v)}
              suffixIcon={<GlobalOutlined />}
              style={{ width: 112 }}
              options={[
                { value: "en", label: "English" },
                { value: "zh-HK", label: "繁體中文" },
                { value: "zh-CN", label: "简体中文" },
              ]}
            />
            <Button icon={<ReloadOutlined />} onClick={loadAll} loading={loading}>
              {t("header.refresh")}
            </Button>
            <Popconfirm
              title={t("header.stopConfirm")}
              okText={t("header.stopOk")}
              okButtonProps={{ danger: true }}
              onConfirm={handleShutdown}
            >
              <Button danger icon={<PoweroffOutlined />}>
                {t("header.stopServer")}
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
              message={t("onboarding.title")}
              description={
                <Space.Compact style={{ width: "100%", maxWidth: 640, marginTop: 8 }}>
                  <Input
                    value={libInput}
                    onChange={(e) => setLibInput(e.target.value)}
                    placeholder={t("onboarding.placeholder")}
                    onPressEnter={() => handleSaveLibrary(libInput)}
                  />
                  <Button type="primary" onClick={() => handleSaveLibrary(libInput)}>
                    {t("onboarding.save")}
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
                    <Statistic
                      title={t("stats.library")}
                      value={skillsData?.counts.library ?? 0}
                      valueStyle={{ color: "#38bdf8" }}
                    />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic
                      title={t("stats.targets")}
                      value={targets.length}
                      valueStyle={{ color: "#34d399" }}
                    />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic
                      title={t("stats.localUnmigrated")}
                      value={skillsData?.counts.target_local ?? 0}
                      valueStyle={{ color: "#fbbf24" }}
                    />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic
                      title={t("stats.builtin")}
                      value={skillsData?.counts.builtin ?? 0}
                      valueStyle={{ color: "#818cf8" }}
                    />
                  </Card>
                </Col>
                <Col xs={12} sm={8} md={4}>
                  <Card size="small">
                    <Statistic
                      title={t("stats.plugins")}
                      value={skillsData?.counts.plugin ?? 0}
                      valueStyle={{ color: "#c084fc" }}
                    />
                  </Card>
                </Col>
              </Row>

              <Space wrap style={{ width: "100%", justifyContent: "space-between", marginBottom: 16 }}>
                <Input
                  allowClear
                  prefix={<SearchOutlined />}
                  placeholder={t("skills.searchPlaceholder")}
                  style={{ width: 340 }}
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                <Segmented
                  value={scopeFilter}
                  onChange={(v) => setScopeFilter(String(v))}
                  options={[
                    { label: t("skills.filter.all"), value: "all" },
                    { label: t("skills.filter.library"), value: "library" },
                    { label: t("skills.filter.target_local"), value: "target_local" },
                    { label: t("skills.filter.builtin"), value: "builtin" },
                    { label: t("skills.filter.plugin"), value: "plugin" },
                  ]}
                />
              </Space>

              {filteredSkills.length === 0 ? (
                <Card>
                  <Empty description={t("skills.empty")} />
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
                          <div>{renderScopeTag(skill.scope, skill.source_name)}</div>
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
                            {targets.map((tgt) => {
                              const st = skill.targets?.[tgt.id]?.state || "unlinked";
                              if (st === "local_dir") {
                                return (
                                  <Tooltip
                                    key={tgt.id}
                                    title={t("skills.localTooltip", { target: tgt.name })}
                                  >
                                    <Tag
                                      color="warning"
                                      icon={<WarningOutlined />}
                                      style={{ cursor: "pointer", margin: 0 }}
                                      onClick={() => {
                                        setNav("targets");
                                        handleInspectMigration(tgt.id);
                                      }}
                                    >
                                      {t("skills.localBadge", { target: tgt.name })}
                                    </Tag>
                                  </Tooltip>
                                );
                              }
                              const isLinked = st === "linked";
                              return (
                                <Tag
                                  key={tgt.id}
                                  color={isLinked ? "success" : "default"}
                                  icon={<LinkOutlined />}
                                  style={{ cursor: "pointer", margin: 0 }}
                                  onClick={() =>
                                    handleToggleTarget(skill.folder_name, tgt.id, !isLinked)
                                  }
                                >
                                  {tgt.name}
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
                              {t("skills.adoptBtn")}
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
              <Card title={t("targets.libraryCard")}>
                <Space.Compact style={{ width: "100%", maxWidth: 680 }}>
                  <Input
                    value={libInput}
                    onChange={(e) => setLibInput(e.target.value)}
                    placeholder={t("onboarding.placeholder")}
                    onPressEnter={() => handleSaveLibrary(libInput)}
                  />
                  <Button type="primary" onClick={() => handleSaveLibrary(libInput)}>
                    {t("targets.savePath")}
                  </Button>
                </Space.Compact>
                {config?.config_file && (
                  <div style={{ marginTop: 8 }}>
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      {t("targets.configFile")} <code>{config.config_file}</code>
                    </Text>
                  </div>
                )}
              </Card>

              <Card title={t("targets.configuredCard")}>
                <Table
                  rowKey="id"
                  pagination={false}
                  dataSource={config?.targets || []}
                  columns={[
                    {
                      title: t("targets.col.target"),
                      dataIndex: "name",
                      render: (name: string, rec) => (
                        <Space>
                          <Text strong>{name}</Text>
                          <Tag>{rec.id}</Tag>
                        </Space>
                      ),
                    },
                    {
                      title: t("targets.col.path"),
                      dataIndex: "path",
                      render: (p: string) => <code>{p}</code>,
                    },
                    {
                      title: t("targets.col.status"),
                      dataIndex: "exists",
                      render: (ok: boolean) =>
                        ok ? (
                          <Tag color="success">{t("targets.status.detected")}</Tag>
                        ) : (
                          <Tag color="warning">{t("targets.status.missing")}</Tag>
                        ),
                    },
                    {
                      title: t("targets.col.actions"),
                      render: (_: unknown, rec) => (
                        <Space>
                          <Button size="small" onClick={() => handleInspectMigration(rec.id)}>
                            {t("targets.checkMigration")}
                          </Button>
                          <Popconfirm
                            title={t("targets.removeConfirm", { name: rec.name })}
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
                    {t("targets.addTitle")}
                  </Text>
                  <Form form={targetForm} layout="inline" onFinish={handleAddTarget}>
                    <Form.Item
                      name="name"
                      rules={[{ required: true, message: t("targets.nameRequired") }]}
                    >
                      <Input placeholder={t("targets.addNamePlaceholder")} />
                    </Form.Item>
                    <Form.Item
                      name="path"
                      rules={[{ required: true, message: t("targets.pathRequired") }]}
                    >
                      <Input placeholder={t("targets.addPathPlaceholder")} style={{ width: 280 }} />
                    </Form.Item>
                    <Form.Item>
                      <Button type="primary" htmlType="submit" icon={<PlusOutlined />}>
                        {t("targets.addBtn")}
                      </Button>
                    </Form.Item>
                  </Form>
                </div>
              </Card>

              {migrationReport && (
                <Card
                  title={t("migration.title", { target: migrationReport.target_name })}
                  extra={
                    <Button size="small" onClick={() => setMigrationReport(null)}>
                      {t("migration.close")}
                    </Button>
                  }
                >
                  {migrationReport.has_git && (
                    <Alert
                      type="warning"
                      showIcon
                      style={{ marginBottom: 12 }}
                      message={t("migration.hasGitWarn")}
                    />
                  )}
                  {migrationReport.items.length === 0 ? (
                    <Alert type="success" showIcon message={t("migration.allClean")} />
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
                              onClick={() =>
                                handleAdopt(migrationReport.target, item.folder_name, false)
                              }
                            >
                              {t("migration.convertBtn")}
                            </Button>,
                            item.status === "local_differs" ? (
                              <Button
                                key="overwrite"
                                size="small"
                                onClick={() =>
                                  handleAdopt(migrationReport.target, item.folder_name, true)
                                }
                              >
                                {t("migration.overwriteBtn")}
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
                  message={t("git.secretTitle")}
                  description={
                    <Space direction="vertical" size={8}>
                      <div>{t("git.secretDesc", { files: secretWarnings.join(", ") })}</div>
                      <Button
                        danger
                        size="small"
                        onClick={() =>
                          handleGitAction(() => api.gitIgnore(secretWarnings), t("msg.ignored"))
                        }
                      >
                        {t("git.addGitignore")}
                      </Button>
                    </Space>
                  }
                />
              )}

              <Card
                title={t("git.cardTitle")}
                extra={
                  <Space>
                    <Button
                      loading={gitBusy}
                      icon={<SyncOutlined />}
                      onClick={() => handleGitAction(() => api.gitFetch(), t("msg.fetched"))}
                    >
                      {t("git.fetch")}
                    </Button>
                    <Button
                      loading={gitBusy}
                      icon={<CloudDownloadOutlined />}
                      onClick={() => handleGitAction(() => api.gitPull(), t("msg.pulled"))}
                    >
                      {t("git.pull")}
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
                      {t("git.viewDiff")}
                    </Button>
                  </Space>
                }
              >
                {!gitStatus?.is_repo ? (
                  <Alert type="warning" showIcon message={gitStatus?.error || t("git.notRepo")} />
                ) : (
                  <Space direction="vertical" size={14} style={{ width: "100%" }}>
                    <Descriptions size="small" bordered column={{ xs: 1, sm: 3 }}>
                      <Descriptions.Item label={t("git.branch")}>
                        <Tag color="cyan">{gitStatus.branch}</Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label={t("git.sync")}>
                        ↑ {gitStatus.ahead ?? 0} / ↓ {gitStatus.behind ?? 0}
                      </Descriptions.Item>
                      <Descriptions.Item label={t("git.state")}>
                        {gitStatus.clean ? (
                          <Tag color="success">{t("git.clean")}</Tag>
                        ) : (
                          <Tag color="gold">{t("git.changesCount", { count: changeCount })}</Tag>
                        )}
                      </Descriptions.Item>
                    </Descriptions>

                    {(gitStatus.changes || []).length > 0 && (
                      <List
                        size="small"
                        bordered
                        header={<Text strong>{t("git.workingTree")}</Text>}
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
                        <div
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            marginBottom: 6,
                          }}
                        >
                          <Text strong>{t("git.diffPreview")}</Text>
                          <Button size="small" onClick={() => setGitDiff(null)}>
                            {t("git.hide")}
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
                        placeholder={t("git.commitPlaceholder")}
                      />
                      <Button
                        loading={gitBusy}
                        onClick={() => {
                          const msg = commitMsg.trim() || "chore(skills): update skills";
                          handleGitAction(() => api.gitSync(msg, false), t("msg.committed"));
                          setCommitMsg("");
                        }}
                      >
                        {t("git.commitOnly")}
                      </Button>
                      <Button
                        type="primary"
                        loading={gitBusy}
                        onClick={() => {
                          const msg = commitMsg.trim() || "chore(skills): sync skills";
                          handleGitAction(() => api.gitSync(msg, true), t("msg.pushed"));
                          setCommitMsg("");
                        }}
                      >
                        {t("git.commitPush")}
                      </Button>
                    </Space.Compact>

                    <List
                      size="small"
                      bordered
                      header={<Text strong>{t("git.recentCommits")}</Text>}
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
                      {t("discover.title")}
                    </Title>
                    <Text type="secondary">{t("discover.desc")}</Text>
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
              {renderScopeTag(selectedSkill.scope, selectedSkill.source_name)}
            </Space>
          ) : (
            t("drawer.titleFallback")
          )
        }
        extra={
          selectedSkill && (
            <Button
              size="small"
              icon={<CopyOutlined />}
              onClick={async () => {
                await navigator.clipboard.writeText(selectedSkill.skill_file);
                message.success(t("drawer.copied"));
              }}
            >
              {t("drawer.copyPath")}
            </Button>
          )
        }
      >
        {selectedSkill && (
          <Space direction="vertical" size={16} style={{ width: "100%" }}>
            {selectedSkill.scope === "library" && targets.length > 0 && (
              <Card size="small" title={t("drawer.targetDist")}>
                <Space direction="vertical" style={{ width: "100%" }}>
                  {targets.map((tgt) => {
                    const st = selectedSkill.targets?.[tgt.id]?.state || "unlinked";
                    const isLocal = st === "local_dir";
                    return (
                      <div
                        key={tgt.id}
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                        }}
                      >
                        <Space>
                          <Text strong>{tgt.name}</Text>
                          <Text type="secondary" code style={{ fontSize: 11 }}>
                            {tgt.path}
                          </Text>
                        </Space>
                        {isLocal ? (
                          <Tag color="warning">{t("drawer.localMigrate")}</Tag>
                        ) : (
                          <Switch
                            checked={st === "linked"}
                            checkedChildren={t("drawer.linked")}
                            unCheckedChildren={t("drawer.off")}
                            onChange={(checked) =>
                              handleToggleTarget(selectedSkill.folder_name, tgt.id, checked)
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
              <Descriptions.Item label={t("drawer.file")}>
                <code>{selectedSkill.skill_file}</code>
              </Descriptions.Item>
              <Descriptions.Item label={t("drawer.updated")}>
                {selectedSkill.updated_at} ({(selectedSkill.size_bytes / 1024).toFixed(1)} KB)
              </Descriptions.Item>
              <Descriptions.Item label={t("drawer.description")}>
                {selectedSkill.description}
              </Descriptions.Item>
            </Descriptions>

            <Tabs
              items={[
                {
                  key: "preview",
                  label: t("drawer.tabPreview"),
                  children: (
                    <div className="markdown-body">
                      <ReactMarkdown>{stripFrontmatter(selectedSkill.content || "")}</ReactMarkdown>
                    </div>
                  ),
                },
                {
                  key: "raw",
                  label: t("drawer.tabRaw"),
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
