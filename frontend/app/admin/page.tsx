"use client";

import { Activity, AlertTriangle, Bot, CheckCircle2, Database, ExternalLink, FileText, Flag, Link2, RefreshCw, Save, Search, ShieldCheck, ShieldAlert, Users } from "lucide-react";
import { useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/state";
import type { AdminStats } from "@/lib/types";

interface LogItem {
  id: string;
  task: string;
  provider: string;
  model: string;
  prompt_version: string;
  tokens_in: number;
  tokens_out: number;
  latency_ms: number;
  cost_usd: number;
  success: boolean;
  error: string;
  created_at: string;
}

interface PromptItem {
  id: string;
  key: string;
  version: string;
  title: string;
  body: string;
  variables: string[];
  model_task: string;
  enabled: boolean;
}

interface SearchWebItem {
  title: string;
  url: string;
  snippet: string;
  provider: string;
}

interface ReportItem {
  id: string;
  post_id: string;
  post_title: string;
  reason: string;
  detail: string;
  status: string;
  created_at: string;
}

const TOKEN_KEY = "shuaxue_admin_token";

export default function AdminPage() {
  const [token, setToken] = useState("");
  const [savedToken, setSavedToken] = useState("");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [logs, setLogs] = useState<LogItem[]>([]);
  const [prompts, setPrompts] = useState<PromptItem[]>([]);
  const [selected, setSelected] = useState<PromptItem | null>(null);
  const [editBody, setEditBody] = useState("");
  const [editVersion, setEditVersion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [verifyInfo, setVerifyInfo] = useState("");
  const [verifyLoading, setVerifyLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchWebItem[]>([]);
  const [searchError, setSearchError] = useState("");
  const [searching, setSearching] = useState(false);
  const [reports, setReports] = useState<ReportItem[]>([]);

  useEffect(() => {
    const stored = sessionStorage.getItem(TOKEN_KEY) || "";
    setToken(stored);
    setSavedToken(stored);
  }, []);

  async function loadAll(useToken: string) {
    if (!useToken) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const headers = { "X-Admin-Token": useToken };
      const [statsData, logsData, promptsData, reportsData] = await Promise.all([
        apiFetch<AdminStats>("/admin/stats?days=7", { headers }),
        apiFetch<{ items: LogItem[] }>("/admin/logs?limit=40", { headers }),
        apiFetch<{ items: PromptItem[] }>("/admin/prompts", { headers }),
        apiFetch<{ open: number; items: ReportItem[] }>("/admin/reports", { headers }),
      ]);
      setStats(statsData);
      setLogs(logsData.items);
      setPrompts(promptsData.items);
      setReports(reportsData.items);
      sessionStorage.setItem(TOKEN_KEY, useToken);
      setSavedToken(useToken);
    } catch (err) {
      setError(err instanceof Error ? err.message : "读取失败");
    } finally {
      setLoading(false);
    }
  }

  function openPrompt(prompt: PromptItem) {
    setSelected(prompt);
    setEditBody(prompt.body);
    setEditVersion(`${prompt.version}-admin`);
  }

  async function savePrompt() {
    if (!selected) return;
    setNotice("");
    try {
      await apiFetch(`/admin/prompts/${selected.key}`, {
        method: "PUT",
        headers: { "X-Admin-Token": savedToken },
        body: JSON.stringify({ version: editVersion, body: editBody, enabled: true }),
      });
      setNotice("新 Prompt 版本已保存；新请求会使用它，旧日志保留原版本。");
      await loadAll(savedToken);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "保存失败");
    }
  }

  async function verifySources() {
    setVerifyLoading(true);
    setVerifyInfo("");
    try {
      const result = await apiFetch<{ checked: number; reachable: number; blocked: number; unreachable: number; unverified: number }>(
        "/admin/sources/verify",
        { method: "POST", headers: { "X-Admin-Token": savedToken }, body: JSON.stringify({}) },
      );
      setVerifyInfo(
        `检查 ${result.checked} 条：可访问 ${result.reachable}，站点拦截 ${result.blocked}，打不开 ${result.unreachable}，未核验 ${result.unverified}。链接可访问不等于事实正确。`,
      );
    } catch (err) {
      setVerifyInfo(err instanceof Error ? err.message : "核验失败");
    } finally {
      setVerifyLoading(false);
    }
  }

  async function runSearch() {
    const q = searchQuery.trim();
    if (!q) return;
    setSearching(true);
    setSearchError("");
    try {
      const result = await apiFetch<{ provider: string; results: SearchWebItem[] }>(
        `/admin/sources/search?q=${encodeURIComponent(q)}&limit=5`,
        { headers: { "X-Admin-Token": savedToken } },
      );
      setSearchResults(result.results);
      if (result.results.length === 0) setSearchError("没有检索到结果，不编造来源。");
    } catch (err) {
      setSearchError(err instanceof Error ? err.message : "检索失败");
    } finally {
      setSearching(false);
    }
  }

  async function resolveReport(id: string) {
    try {
      await apiFetch(`/admin/reports/${id}/resolve`, {
        method: "POST",
        headers: { "X-Admin-Token": savedToken },
      });
      setReports((prev) => prev.map((item) => (item.id === id ? { ...item, status: "resolved" } : item)));
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "处理失败");
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <header>
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">Admin</p>
        <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight sm:text-3xl">
          管理后台
          <Badge tone="outline">真实统计</Badge>
        </h1>
        <p className="mt-1 text-sm text-muted">只展示实际数据：调用次数、Token、成本、生成日志。Token 只存在后端环境变量。</p>
      </header>

      <div className="mt-4 rounded-card border border-line bg-surface p-4 shadow-soft">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <ShieldCheck size={16} className="text-primary" /> 管理员 Token
        </div>
        <p className="mt-1 text-[11px] text-muted">在 backend/.env 里设置 ADMIN_TOKEN。这里的输入只存在本页面会话。</p>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            type="password"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            placeholder="输入 ADMIN_TOKEN"
            className="h-10 flex-1 rounded-full border border-line bg-surface-2/60 px-4 text-sm outline-none focus:border-primary"
            onKeyDown={(event) => {
              if (event.key === "Enter") void loadAll(token);
            }}
          />
          <Button disabled={loading} onClick={() => void loadAll(token)}>
            {loading ? <RefreshCw size={14} className="animate-spin" /> : <Activity size={14} />}
            读取数据
          </Button>
        </div>
        {error ? <p className="mt-2 text-xs text-danger">{error}</p> : null}
        {notice ? <p className="mt-2 text-xs text-success">{notice}</p> : null}
      </div>

      {stats ? (
        <>
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
            {[
              { label: "用户", value: stats.counts.users, icon: Users },
              { label: "帖子", value: stats.counts.posts, icon: FileText },
              { label: "评论", value: stats.counts.comments, icon: Bot },
              { label: "学习事件", value: stats.counts.learning_events, icon: Activity },
              { label: "待处理报告", value: stats.counts.open_reports, icon: ShieldAlert },
            ].map((item) => (
              <div key={item.label} className="rounded-2xl border border-line bg-surface p-3.5">
                <item.icon size={16} className="text-primary" />
                <p className="mt-2 text-xl font-bold tabular-nums">{item.value}</p>
                <p className="text-[11px] text-muted">{item.label}</p>
              </div>
            ))}
          </div>

          <section className="mt-3 rounded-card border border-line bg-surface p-4 sm:p-5">
            <div className="flex items-center gap-2">
              <Link2 size={16} className="text-primary" />
              <h2 className="text-base font-bold">来源核验与联网检索</h2>
            </div>
            <p className="mt-1 text-[10px] text-muted">链接可访问只代表链接健康，不等于事实正确。联网检索已接 TinyFish；也可切 wikipedia / Tavily / Brave / Serper。</p>
            <div className="mt-3 grid gap-3 md:grid-cols-2">
              <div className="rounded-xl bg-surface-2/50 p-3">
                <p className="text-xs font-semibold">核验所有来源链接</p>
                <Button
                  size="sm"
                  className="mt-2"
                  disabled={verifyLoading || !savedToken}
                  onClick={() => void verifySources()}
                >
                  {verifyLoading ? <RefreshCw size={14} className="animate-spin" /> : <ShieldCheck size={14} />}
                  {verifyLoading ? "核验中" : "开始核验"}
                </Button>
                {verifyInfo ? <p className="mt-2 text-[11px] leading-relaxed text-muted">{verifyInfo}</p> : null}
              </div>
              <div className="rounded-xl bg-surface-2/50 p-3">
                <p className="text-xs font-semibold">联网检索测试</p>
                <div className="mt-2 flex gap-2">
                  <input
                    value={searchQuery}
                    onChange={(event) => setSearchQuery(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") void runSearch();
                    }}
                    placeholder="例如：进程 线程 区别"
                    className="h-9 min-w-0 flex-1 rounded-lg border border-line bg-surface px-2 text-xs outline-none focus:border-primary"
                  />
                  <Button size="sm" disabled={searching || !savedToken} onClick={() => void runSearch()}>
                    {searching ? <RefreshCw size={14} className="animate-spin" /> : <Search size={14} />}
                    搜索
                  </Button>
                </div>
                {searchError ? <p className="mt-2 text-[11px] text-danger">{searchError}</p> : null}
                <div className="mt-2 space-y-2">
                  {searchResults.map((item) => (
                    <a
                      key={item.url}
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block rounded-lg border border-line bg-surface p-2 transition hover:border-primary/40"
                    >
                      <div className="flex items-center gap-1.5">
                        <p className="min-w-0 flex-1 truncate text-[11px] font-semibold">{item.title}</p>
                        <ExternalLink size={11} className="shrink-0 text-muted" />
                      </div>
                      <p className="mt-1 line-clamp-2 text-[10px] leading-relaxed text-muted">{item.snippet}</p>
                    </a>
                  ))}
                </div>
              </div>
            </div>
          </section>

          <section className="mt-3 rounded-card border border-line bg-surface p-4 sm:p-5">
            <div className="flex items-center gap-2">
              <Flag size={16} className="text-primary" />
              <h2 className="text-base font-bold">内容报错</h2>
              <Badge tone="outline" className="text-[9px]">{reports.length} 条</Badge>
            </div>
            {reports.length === 0 ? (
              <p className="mt-2 text-xs text-muted">还没有用户报告。</p>
            ) : (
              <div className="mt-2 space-y-2">
                {reports.slice(0, 8).map((report) => (
                  <div key={report.id} className="flex flex-wrap items-center gap-2 rounded-xl bg-surface-2/50 p-2.5">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold">{report.post_title || report.post_id}</p>
                      <p className="text-[10px] text-muted">{report.reason} · {report.detail || "无说明"}</p>
                    </div>
                    {report.status === "open" ? (
                      <Button size="sm" variant="outline" onClick={() => void resolveReport(report.id)}>
                        标记已处理
                      </Button>
                    ) : (
                      <Badge tone="success" className="text-[9px]">已处理</Badge>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="mt-3 rounded-card border border-line bg-surface p-4 sm:p-5">
            <div className="flex flex-wrap items-center gap-2">
              <Database size={16} className="text-primary" />
              <h2 className="text-base font-bold">AI 成本（最近 {stats.window_days} 天）</h2>
              <Badge tone={stats.ai.offline ? "warning" : "success"}>
                {stats.ai.offline ? "离线引擎" : `${stats.ai.provider} · ${stats.ai.model}`}
              </Badge>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                { label: "调用", value: stats.counts.ai_calls },
                { label: "输入 Token", value: stats.ai.tokens_in },
                { label: "输出 Token", value: stats.ai.tokens_out },
                { label: "成本 USD", value: `$${stats.ai.cost_usd.toFixed(6)}` },
              ].map((item) => (
                <div key={item.label} className="rounded-xl bg-surface-2 p-3">
                  <p className="text-[10px] uppercase tracking-wide text-muted">{item.label}</p>
                  <p className="mt-1 text-sm font-bold tabular-nums">{item.value}</p>
                </div>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-muted">
              <span>今日成本 ${stats.ai.daily_cost_usd.toFixed(6)} / 预算 ${stats.ai.daily_budget_usd.toFixed(2)}</span>
              <span>成功率 {(stats.ai.success_rate * 100).toFixed(1)}%</span>
            </div>
            <div className="mt-3 space-y-1.5">
              {Object.entries(stats.ai.by_task).map(([task, value]) => (
                <div key={task} className="flex items-center gap-2 rounded-lg bg-surface-2 px-3 py-2 text-xs">
                  <span className="font-mono">{task}</span>
                  <span className="text-muted">{value.calls} 次</span>
                  <span className="ml-auto text-muted">{value.tokens} tokens · ${value.cost_usd.toFixed(6)}</span>
                </div>
              ))}
              {Object.keys(stats.ai.by_task).length === 0 ? (
                <p className="text-xs text-muted">暂无调用记录。配置 API Key 后这里会出现真实成本。</p>
              ) : null}
            </div>
          </section>

          <section className="mt-3 rounded-card border border-line bg-surface p-4 sm:p-5">
            <h2 className="text-base font-bold">最近生成日志</h2>
            <div className="mt-2 overflow-x-auto">
              <table className="w-full min-w-[620px] text-left text-xs">
                <thead className="text-[10px] uppercase tracking-wide text-muted">
                  <tr>
                    <th className="py-2">任务</th>
                    <th>Provider</th>
                    <th>Token</th>
                    <th>延迟</th>
                    <th>成本</th>
                    <th>结果</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((log) => (
                    <tr key={log.id} className="border-t border-line">
                      <td className="py-2 font-mono">{log.task}</td>
                      <td className="text-muted">{log.provider}</td>
                      <td className="tabular-nums">{log.tokens_in}/{log.tokens_out}</td>
                      <td className="tabular-nums">{log.latency_ms}ms</td>
                      <td className="tabular-nums">${log.cost_usd.toFixed(6)}</td>
                      <td>
                        {log.success ? (
                          <Badge tone="success" className="text-[9px]">成功</Badge>
                        ) : (
                          <Badge tone="warning" className="text-[9px]">降级/失败</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                  {logs.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-3 text-muted">暂无日志</td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
          </section>

          <section className="mt-3 rounded-card border border-line bg-surface p-4 sm:p-5">
            <h2 className="text-base font-bold">Prompt 模板</h2>
            <p className="mt-1 text-[11px] text-muted">
              Prompt 集中在 backend/prompts；这里修改会写入新版本，日志记录版本号。
            </p>
            <div className="mt-3 space-y-2">
              {prompts.map((prompt) => (
                <button
                  key={prompt.id}
                  type="button"
                  onClick={() => openPrompt(prompt)}
                  className="flex w-full items-center gap-2 rounded-xl border border-line bg-surface-2/50 px-3 py-2.5 text-left text-xs transition hover:border-primary/40"
                >
                  <span className="font-mono font-semibold">{prompt.key}</span>
                  <Badge tone="outline" className="text-[9px]">v{prompt.version}</Badge>
                  <span className="truncate text-muted">{prompt.title}</span>
                  <span className="ml-auto text-[10px] text-muted">{prompt.model_task}</span>
                </button>
              ))}
            </div>
          </section>

          {selected ? (
            <section className="mt-3 rounded-card border border-primary/30 bg-surface p-4 sm:p-5">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-bold">编辑 {selected.key}</h2>
                <Badge tone="primary">当前 v{selected.version}</Badge>
                <Button variant="ghost" size="sm" className="ml-auto" onClick={() => setSelected(null)}>
                  关闭
                </Button>
              </div>
              <label className="mt-3 block text-xs font-semibold">
                新版本号
                <input
                  value={editVersion}
                  onChange={(event) => setEditVersion(event.target.value)}
                  className="mt-1 h-9 w-full rounded-lg border border-line bg-surface-2/60 px-3 text-xs outline-none focus:border-primary"
                />
              </label>
              <label className="mt-3 block text-xs font-semibold">
                Prompt 正文
                <textarea
                  value={editBody}
                  onChange={(event) => setEditBody(event.target.value)}
                  rows={14}
                  className="mt-1 w-full rounded-xl border border-line bg-surface-2/60 p-3 font-mono text-[11px] leading-relaxed outline-none focus:border-primary"
                />
              </label>
              <div className="mt-3 flex items-center gap-2">
                <Button onClick={() => void savePrompt()}>
                  <Save size={14} /> 保存新版本
                </Button>
                <span className="text-[10px] text-muted">保存后不会影响已生成的日志</span>
              </div>
            </section>
          ) : null}

          <div className="mt-4 flex items-start gap-2 rounded-card border border-warning/30 bg-warning/5 p-3 text-xs text-warning">
            <AlertTriangle size={15} className="mt-0.5 shrink-0" />
            <p>本机没有 Docker/PostgreSQL，RLS 与 pgvector 迁移已提供但未在真实 Postgres 上执行。生产部署前必须跑一次隔离测试。</p>
          </div>
        </>
      ) : loading ? (
        <div className="mt-4 space-y-3">
          <div className="skeleton h-24 rounded-card" />
          <div className="skeleton h-48 rounded-card" />
        </div>
      ) : error ? (
        <div className="mt-4">
          <ErrorState message={error} onRetry={() => void loadAll(token)} />
        </div>
      ) : null}
    </div>
  );
}
