"use client";

import { CalendarClock, ChevronRight, Flame, GraduationCap, LogOut, Mail, Pencil, Settings2, Sparkles, Target, Trash2, UserPlus } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { PostCard } from "@/components/feed/post-card";
import { useApp } from "@/components/providers/app-provider";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { ErrorState } from "@/components/ui/state";
import type { Counts, DashboardData, MasteryItem, PostCardData, ThemeMode } from "@/lib/types";
import { EVIDENCE_LABEL, cn, timeAgo } from "@/lib/utils";

const EVENT_LABEL: Record<string, string> = {
  view: "读了一篇",
  like: "点了个赞",
  collect: "收藏了",
  comment: "参与了讨论",
  question: "提了个问题",
  quiz: "做了小测",
  explain: "用自己的话解释",
  review: "完成复习",
  goal: "更新学习目标",
  skip: "跳过",
};

const THEMES: Array<{ value: ThemeMode; label: string }> = [
  { value: "light", label: "浅色" },
  { value: "dark", label: "深色" },
  { value: "system", label: "跟随系统" },
];

const DOMAIN_COLORS: Record<string, string> = {
  计算机科学: "#6366F1",
  数学: "#F59E0B",
  人工智能: "#8B5CF6",
  物理学: "#0EA5E9",
  生物学: "#22C55E",
  心理学: "#F97316",
};

export default function MePage() {
  const {
    request,
    user,
    refreshUser,
    logout,
    deleteAccount,
    upgradeAccount,
    theme,
    setTheme,
    textScale,
    setTextScale,
    paceMode,
    setPaceMode,
    showToast,
  } = useApp();
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ display_name: "", goal: "", level: "beginner" });
  const [saving, setSaving] = useState(false);
  const [domain, setDomain] = useState<string>("全部");
  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const [upgradeForm, setUpgradeForm] = useState({ email: "", password: "", display_name: "" });
  const [upgradeLegal, setUpgradeLegal] = useState({ privacy: false, terms: false, refund: false });
  const [upgrading, setUpgrading] = useState(false);
  const [upgradeError, setUpgradeError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await request<DashboardData>("/learning/dashboard");
      setDashboard(data);
      setForm({
        display_name: data.profile.display_name,
        goal: data.profile.goal || "",
        level: data.profile.level,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function saveProfile() {
    setSaving(true);
    try {
      await request("/auth/me", {
        method: "PATCH",
        body: JSON.stringify({
          display_name: form.display_name.trim() || "学习者",
          goal: form.goal.trim() || null,
          level: form.level,
        }),
      });
      await refreshUser();
      await load();
      setEditing(false);
      showToast("资料已更新", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "保存失败", "error");
    } finally {
      setSaving(false);
    }
  }

  async function upgrade() {
    setUpgradeError("");
    if (upgradeForm.password.length < 8) {
      setUpgradeError("密码至少 8 位");
      return;
    }
    if (!upgradeLegal.privacy || !upgradeLegal.terms || !upgradeLegal.refund) {
      setUpgradeError("请勾选隐私通知、服务条款和退款条款");
      return;
    }
    setUpgrading(true);
    try {
      await upgradeAccount({
        email: upgradeForm.email.trim(),
        password: upgradeForm.password,
        display_name: upgradeForm.display_name.trim() || undefined,
        accept_privacy: upgradeLegal.privacy,
        accept_terms: upgradeLegal.terms,
        accept_refund: upgradeLegal.refund,
      });
      setUpgradeOpen(false);
      await load();
      showToast("已绑定邮箱，学习进度会保留", "success");
    } catch (err) {
      setUpgradeError(err instanceof Error ? err.message : "绑定失败");
    } finally {
      setUpgrading(false);
    }
  }

  async function removeAccount() {
    if (!window.confirm("删除账户会同时删除学习记录、评论、记忆和教材，且不可恢复。确定继续吗？")) return;
    try {
      await deleteAccount();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "删除失败", "error");
    }
  }

  async function review(nodeId: string, name: string) {
    try {
      const data = await request<{ message: string }>("/learning/review", {
        method: "POST",
        body: JSON.stringify({ node_id: nodeId }),
      });
      showToast(`${name}：${data.message}`, "success");
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "复习失败", "error");
    }
  }

  async function reactPost(id: string, kind: "like" | "collect") {
    try {
      const data = await request<{ counts: Counts }>(`/posts/${id}/reactions`, {
        method: "POST",
        body: JSON.stringify({ kind }),
      });
      setDashboard((prev) =>
        prev
          ? {
              ...prev,
              collections: prev.collections.map((post): PostCardData =>
                post.id === id ? { ...post, counts: data.counts } : post,
              ),
            }
          : prev,
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "操作失败", "error");
    }
  }

  const visibleMastery = useMemo(() => {
    if (!dashboard) return [];
    const items = dashboard.mastery;
    return domain === "全部" ? items : items.filter((item) => item.domain === domain);
  }, [dashboard, domain]);

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <div className="skeleton h-40 w-full rounded-card" />
        <div className="grid grid-cols-4 gap-2">
          {[0, 1, 2, 3].map((index) => (
            <div key={index} className="skeleton h-20 rounded-2xl" />
          ))}
        </div>
        <div className="skeleton h-64 w-full rounded-card" />
      </div>
    );
  }

  if (error || !dashboard) {
    return <ErrorState message={error || "加载失败"} onRetry={() => void load()} />;
  }

  const stats = dashboard.stats;

  return (
    <div className="mx-auto max-w-4xl">
      <header className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">Profile</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">我的学习</h1>
          <p className="mt-1 text-sm text-muted">连续天数只用来鼓励，不会因为你休息而扣分。</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
          <Pencil size={14} /> 编辑
        </Button>
      </header>

      <section className="mt-5 overflow-hidden rounded-card border border-line bg-surface shadow-soft">
        <div
          className="h-20 w-full"
          style={{
            background:
              "linear-gradient(120deg, color-mix(in srgb, var(--primary) 22%, transparent), color-mix(in srgb, var(--accent) 18%, transparent))",
          }}
        />
        <div className="-mt-10 px-5 pb-5">
          <Avatar
            name={dashboard.profile.display_name}
            seed={dashboard.profile.avatar_seed}
            size="lg"
            className="ring-4 ring-surface"
          />
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <h2 className="text-xl font-bold">{dashboard.profile.display_name}</h2>
            <Badge tone="outline">{dashboard.profile.level}</Badge>
            <Badge tone="primary" className="gap-1">
              <Flame size={11} /> 连续 {dashboard.profile.streak_days} 天
            </Badge>
          </div>
          <p className="mt-1 text-xs text-muted">
            {user?.account_type === "email" ? `邮箱账户：${user.email}` : "匿名账户 · 数据只属于你 · 可绑定邮箱保存进度"}
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-surface-2 px-3 py-2 text-sm">
            <Target size={15} className="text-primary" />
            {dashboard.profile.goal ? (
              <span className="min-w-0 flex-1 truncate">{dashboard.profile.goal}</span>
            ) : (
              <span className="flex-1 text-muted">还没设置学习目标</span>
            )}
            <Link href="/learn" className="inline-flex items-center text-xs font-medium text-primary">
              去设置 <ChevronRight size={12} />
            </Link>
          </div>
        </div>
      </section>

      <section className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {[
          { label: "连续学习", value: `${stats.streak_days} 天`, icon: Flame, tone: "text-accent" },
          { label: "学习中", value: stats.active_nodes, icon: Sparkles, tone: "text-primary" },
          { label: "已掌握", value: stats.mastered_nodes, icon: GraduationCap, tone: "text-success" },
          { label: "待复习", value: stats.due_reviews, icon: CalendarClock, tone: "text-warning" },
        ].map((item) => (
          <div key={item.label} className="rounded-2xl border border-line bg-surface p-3.5 shadow-soft">
            <item.icon size={17} className={item.tone} />
            <p className="mt-2 text-xl font-bold tabular-nums">{item.value}</p>
            <p className="text-[11px] text-muted">{item.label}</p>
          </div>
        ))}
      </section>

      {dashboard.due_reviews.length > 0 ? (
        <section className="mt-5 rounded-card border border-warning/30 bg-warning/5 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-warning">
            <CalendarClock size={16} /> 待复习
          </div>
          <div className="mt-3 space-y-2">
            {dashboard.due_reviews.slice(0, 5).map((node: MasteryItem) => (
              <div key={node.node_id} className="flex items-center gap-2 rounded-xl bg-surface p-2.5">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{node.name}</p>
                  <p className="text-[10px] text-muted">
                    掌握度 {node.score} · 上次 {timeAgo(node.last_studied_at)}
                  </p>
                </div>
                <Button size="sm" variant="outline" onClick={() => void review(node.node_id, node.name)}>
                  复习
                </Button>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="mt-5 rounded-card border border-line bg-surface p-4 shadow-soft sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-lg font-bold">知识掌握</h2>
          <div className="no-scrollbar ml-auto flex gap-1 overflow-x-auto">
            {["全部", ...Object.keys(DOMAIN_COLORS)].map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setDomain(item)}
                className={cn(
                  "shrink-0 rounded-full px-2.5 py-1 text-[11px] transition",
                  domain === item ? "bg-primary text-primary-ink" : "bg-surface-2 text-muted hover:text-ink",
                )}
              >
                {item}
              </button>
            ))}
          </div>
        </div>
        {visibleMastery.length === 0 ? (
          <p className="mt-3 rounded-xl bg-surface-2 p-3 text-xs text-muted">
            还没有掌握记录。先去刷一篇，再做一个小测。
          </p>
        ) : (
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {visibleMastery.slice(0, 12).map((item) => (
              <div key={item.node_id} className="rounded-xl border border-line bg-surface-2/50 p-3">
                <div className="flex items-center gap-2">
                  <p className="min-w-0 flex-1 truncate text-sm font-medium">{item.name}</p>
                  <Badge
                    tone={item.score >= 80 ? "success" : item.evidence_level === "interest" ? "neutral" : "primary"}
                    className="text-[9px]"
                  >
                    {item.score}
                  </Badge>
                </div>
                <Progress value={item.score} className="mt-2 h-1.5" />
                <p className="mt-1 text-[10px] text-muted">
                  {EVIDENCE_LABEL[item.evidence_level] || item.evidence_level} · {item.domain}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="mt-5 rounded-card border border-line bg-surface p-4 shadow-soft sm:p-5">
        <div className="flex items-center gap-2">
          <h2 className="text-lg font-bold">知识图谱</h2>
          <span className="ml-auto text-[11px] text-muted">颜色越亮 = 掌握越高</span>
        </div>
        <KnowledgeGraph data={dashboard} />
        <div className="mt-2 flex flex-wrap gap-3 text-[10px] text-muted">
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-surface-2 ring-1 ring-line" /> 未开始</span>
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-primary" /> 学习中</span>
          <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-success" /> 已掌握</span>
        </div>
      </section>

      <section className="mt-5">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold">我的收藏</h2>
          <Link href="/" className="text-xs text-primary">去发现更多</Link>
        </div>
        {dashboard.collections.length === 0 ? (
          <p className="mt-3 rounded-card border border-dashed border-line bg-surface p-6 text-center text-sm text-muted">
            还没有收藏。收藏只是参与信号，不等于掌握。
          </p>
        ) : (
          <div className="masonry mt-3">
            {dashboard.collections.map((post, index) => (
              <PostCard key={post.id} post={post} index={index} onReact={reactPost} />
            ))}
          </div>
        )}
      </section>

      {dashboard.recent_events.length > 0 ? (
        <section className="mt-5 rounded-card border border-line bg-surface p-4 sm:p-5">
          <h2 className="text-lg font-bold">最近学习记录</h2>
          <div className="mt-3 space-y-2">
            {dashboard.recent_events.map((event) => (
              <div key={event.id} className="flex items-center gap-2 text-xs">
                <span className="h-1.5 w-1.5 rounded-full bg-primary" />
                <span className="font-medium">{EVENT_LABEL[event.type] || event.type}</span>
                {event.post_id ? (
                  <Link href={`/post/${event.post_id}`} className="truncate text-muted hover:text-ink">
                    查看帖子
                  </Link>
                ) : null}
                <span className="ml-auto shrink-0 text-[10px] text-muted">{timeAgo(event.created_at)}</span>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="mt-5 rounded-card border border-line bg-surface p-4 sm:p-5">
        <div className="flex items-center gap-2">
          <Settings2 size={16} className="text-primary" />
          <h2 className="text-lg font-bold">阅读设置</h2>
        </div>
        <div className="mt-4 space-y-4">
          <div>
            <p className="text-xs font-semibold">主题</p>
            <div className="mt-1.5 flex gap-2">
              {THEMES.map((item) => (
                <Button
                  key={item.value}
                  size="sm"
                  variant={theme === item.value ? "primary" : "outline"}
                  onClick={() => setTheme(item.value)}
                >
                  {item.label}
                </Button>
              ))}
            </div>
          </div>
          <div>
            <p className="text-xs font-semibold">字号</p>
            <div className="mt-1.5 flex gap-2">
              {[
                { value: 90, label: "小" },
                { value: 100, label: "标准" },
                { value: 112, label: "大" },
                { value: 125, label: "特大" },
              ].map((item) => (
                <Button
                  key={item.value}
                  size="sm"
                  variant={textScale === item.value ? "primary" : "outline"}
                  onClick={() => setTextScale(item.value)}
                >
                  {item.label}
                </Button>
              ))}
            </div>
          </div>
          <div>
            <p className="text-xs font-semibold">信息流节奏</p>
            <div className="mt-1.5 flex gap-2">
              <Button
                size="sm"
                variant={paceMode === "normal" ? "primary" : "outline"}
                onClick={() => setPaceMode("normal")}
              >
                正常刷
              </Button>
              <Button
                size="sm"
                variant={paceMode === "slow" ? "primary" : "outline"}
                onClick={() => setPaceMode("slow")}
              >
                慢刷（每 6 篇暂停）
              </Button>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
            <Button asChild variant="outline" size="sm">
              <Link href="/settings/personas">
                <Settings2 size={14} /> AI 人格设置
              </Link>
            </Button>
            {user?.account_type === "anonymous" ? (
              <Button variant="primary" size="sm" onClick={() => setUpgradeOpen(true)}>
                <UserPlus size={14} /> 绑定邮箱保存进度
              </Button>
            ) : null}
            <Button variant="ghost" size="sm" onClick={logout}>
              <LogOut size={14} /> 退出登录
            </Button>
            <Button variant="ghost" size="sm" onClick={() => void removeAccount()}>
              <Trash2 size={14} /> 删除账户
            </Button>
          </div>
          <div className="mt-3 flex flex-wrap gap-3 border-t border-line pt-3 text-[11px] text-muted">
            <Link href="/privacy" className="hover:text-ink">隐私通知</Link>
            <Link href="/terms" className="hover:text-ink">服务条款</Link>
            <Link href="/refund" className="hover:text-ink">退款条款</Link>
            <span>当前 MVP 免费，无自动扣费</span>
          </div>
        </div>
      </section>

      <Dialog open={editing} onOpenChange={setEditing}>
        <DialogContent>
          <DialogTitle>编辑资料</DialogTitle>
          <DialogDescription>这些信息只用于你自己的学习体验。</DialogDescription>
          <div className="mt-4 space-y-3">
            <label className="block">
              <span className="text-xs font-semibold">显示名称</span>
              <input
                value={form.display_name}
                onChange={(event) => setForm((prev) => ({ ...prev, display_name: event.target.value }))}
                maxLength={40}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            <label className="block">
              <span className="text-xs font-semibold">学习目标</span>
              <input
                value={form.goal}
                onChange={(event) => setForm((prev) => ({ ...prev, goal: event.target.value }))}
                placeholder="例如：我想学习计算机科学"
                maxLength={200}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            <label className="block">
              <span className="text-xs font-semibold">当前水平</span>
              <select
                value={form.level}
                onChange={(event) => setForm((prev) => ({ ...prev, level: event.target.value }))}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              >
                <option value="beginner">入门</option>
                <option value="intermediate">进阶</option>
                <option value="advanced">高级</option>
              </select>
            </label>
          </div>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="outline" onClick={() => setEditing(false)}>
              取消
            </Button>
            <Button disabled={saving} onClick={() => void saveProfile()}>
              {saving ? "保存中" : "保存"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={upgradeOpen} onOpenChange={setUpgradeOpen}>
        <DialogContent>
          <DialogTitle>绑定邮箱，保存学习进度</DialogTitle>
          <DialogDescription>升级后仍是同一个账户，评论、记忆、教材和掌握度都会保留。</DialogDescription>
          <div className="mt-4 space-y-3">
            <label className="block text-xs font-semibold">
              显示名称（可选）
              <input
                value={upgradeForm.display_name}
                onChange={(event) => setUpgradeForm((prev) => ({ ...prev, display_name: event.target.value }))}
                maxLength={40}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            <label className="block text-xs font-semibold">
              邮箱
              <input
                type="email"
                value={upgradeForm.email}
                onChange={(event) => setUpgradeForm((prev) => ({ ...prev, email: event.target.value }))}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            <label className="block text-xs font-semibold">
              密码（至少 8 位）
              <input
                type="password"
                value={upgradeForm.password}
                onChange={(event) => setUpgradeForm((prev) => ({ ...prev, password: event.target.value }))}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            <div className="space-y-2 rounded-xl bg-surface-2/50 p-3 text-[11px] text-muted">
              <label className="flex items-start gap-2">
                <input type="checkbox" checked={upgradeLegal.privacy} onChange={(e) => setUpgradeLegal((prev) => ({ ...prev, privacy: e.target.checked }))} className="mt-0.5" />
                <span>接受 <Link href="/privacy" className="text-primary">隐私通知</Link></span>
              </label>
              <label className="flex items-start gap-2">
                <input type="checkbox" checked={upgradeLegal.terms} onChange={(e) => setUpgradeLegal((prev) => ({ ...prev, terms: e.target.checked }))} className="mt-0.5" />
                <span>接受 <Link href="/terms" className="text-primary">服务条款</Link></span>
              </label>
              <label className="flex items-start gap-2">
                <input type="checkbox" checked={upgradeLegal.refund} onChange={(e) => setUpgradeLegal((prev) => ({ ...prev, refund: e.target.checked }))} className="mt-0.5" />
                <span>已阅读 <Link href="/refund" className="text-primary">退款条款</Link></span>
              </label>
            </div>
            {upgradeError ? <p className="rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{upgradeError}</p> : null}
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setUpgradeOpen(false)}>取消</Button>
              <Button disabled={upgrading} onClick={() => void upgrade()}>
                <Mail size={14} /> {upgrading ? "绑定中" : "绑定邮箱"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function KnowledgeGraph({ data }: { data: DashboardData }) {
  const nodes = data.graph.nodes;
  const domains = Object.keys(DOMAIN_COLORS);
  const nodeMap = new Map(nodes.map((node) => [node.id, node]));
  const positions = new Map<string, { x: number; y: number }>();
  domains.forEach((domain, domainIndex) => {
    const domainNodes = nodes.filter((node) => node.domain === domain);
    domainNodes.forEach((node, nodeIndex) => {
      positions.set(node.id, { x: 90 + domainIndex * 160, y: 46 + nodeIndex * 48 });
    });
  });
  const height = Math.max(...domains.map((domain) => nodes.filter((node) => node.domain === domain).length), 1) * 48 + 40;
  const width = domains.length * 160 + 60;

  return (
    <div className="scrollbar-thin mt-3 overflow-x-auto rounded-2xl bg-surface-2/40 p-2">
      <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label="知识图谱">
        {domains.map((domain, index) => (
          <text
            key={domain}
            x={90 + index * 160}
            y={18}
            textAnchor="middle"
            fill="var(--muted)"
            fontSize="10"
            fontWeight="600"
          >
            {domain}
          </text>
        ))}
        {data.graph.edges.map((edge) => {
          const from = positions.get(edge.from);
          const to = positions.get(edge.to);
          if (!from || !to) return null;
          return (
            <line
              key={`${edge.from}-${edge.to}`}
              x1={from.x}
              y1={from.y}
              x2={to.x}
              y2={to.y}
              stroke="var(--line)"
              strokeWidth="1.5"
            />
          );
        })}
        {nodes.map((node) => {
          const pos = positions.get(node.id);
          if (!pos) return null;
          const color =
            node.score >= 80 ? "var(--success)" : node.score > 0 ? "var(--primary)" : "var(--surface-2)";
          return (
            <g key={node.id}>
              <circle
                cx={pos.x}
                cy={pos.y}
                r={node.score > 0 ? 10 : 8}
                fill={color}
                stroke={node.score > 0 ? "transparent" : "var(--line)"}
                strokeWidth="1"
              />
              <text
                x={pos.x + 15}
                y={pos.y + 4}
                fill="var(--ink)"
                fontSize="9"
                fontWeight={node.score > 0 ? "600" : "400"}
              >
                {node.name.length > 6 ? `${node.name.slice(0, 6)}…` : node.name}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
