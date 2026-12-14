"use client";

import { ArrowRight, BookOpen, CalendarClock, Compass, FileUp, RefreshCw, Sparkles, Target } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { PostCard } from "@/components/feed/post-card";
import { useApp } from "@/components/providers/app-provider";
import { useI18n } from "@/lib/i18n";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { EmptyState, ErrorState } from "@/components/ui/state";
import type { Counts, DashboardData, GoalResponse, MaterialDetailData, MaterialSummary, PostCardData } from "@/lib/types";
import { EVIDENCE_LABEL } from "@/lib/utils";

const EXAMPLES = ["我想学习计算机科学", "我想搞懂概率", "我想了解大语言模型", "我想学免疫系统"];

export default function LearnPage() {
  const { request, showToast } = useApp();
  const { t } = useI18n();
  const [goal, setGoal] = useState("");
  const [result, setResult] = useState<GoalResponse | null>(null);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(false);
  const [reviewing, setReviewing] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [roadmap, setRoadmap] = useState<null | { topic: string; stages: Array<{ name: string; goal: string; status: string; done: number; total: number }> }>(null);
  const [stageBusy, setStageBusy] = useState("");
  const [roadmapOpen, setRoadmapOpen] = useState(false);
  const [topicInfo, setTopicInfo] = useState<null | {
    active_topic: string;
    subtopics: Array<{ slug: string; name: string; summary: string; score: number; quiz_count: number; status: string; post_id: string | null }>;
    mastered: number;
    total: number;
  }>(null);
  const [graph, setGraph] = useState<null | { nodes: Array<{ id: string; slug: string; name: string; domain: string; score: number; post_id: string | null }>; edges: Array<{ from: string; to: string; relation: string }> }>(null);
  const [nextStep, setNextStep] = useState<null | {
    done: boolean;
    node: { slug: string; name: string; domain: string } | null;
    reason: string;
    path: Array<{ slug: string; name: string; status: string; score: number }>;
    post: { id: string; title: string } | null;
    mastered: number;
    total: number;
  }>(null);
  const [materials, setMaterials] = useState<MaterialSummary[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [pasteText, setPasteText] = useState("");
  const [importTitle, setImportTitle] = useState("");
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState("");

  async function loadMaterials() {
    try {
      const data = await request<{ items: MaterialSummary[] }>("/materials");
      setMaterials(data.items);
    } catch {
      // materials are optional; learning plan still works
    }
  }

  async function enterBook(topic: string) {
    try {
      await request("/auth/preferences", { method: "PUT", body: JSON.stringify({ active_topic: topic }) });
      window.location.href = "/";
    } catch (err) {
      showToast(err instanceof Error ? err.message : "进入主题失败", "error");
    }
  }

  async function loadDashboard() {
    try {
      const data = await request<DashboardData>("/learning/dashboard");
      setDashboard(data);
    } catch {
      // learning plan still works without dashboard
    }
  }

  useEffect(() => {
    void loadDashboard();
    void loadMaterials();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function importMaterial() {
    if (!importFile && !pasteText.trim()) {
      setImportError("请选择一个 txt/md/pdf 文件，或粘贴教材文本");
      return;
    }
    setImporting(true);
    setImportError("");
    try {
      const form = new FormData();
      if (importFile) form.append("file", importFile);
      if (pasteText.trim()) form.append("text", pasteText.trim());
      if (importTitle.trim()) form.append("title", importTitle.trim());
      const data = await request<MaterialDetailData>("/materials/import", {
        method: "POST",
        body: form,
      });
      setMaterials((prev) => [
        {
          id: data.id,
          title: data.title,
          topic: data.topic,
          source_type: data.source_type,
          original_filename: data.original_filename,
          char_count: data.char_count,
          lesson_count: data.lesson_count,
          card_count: data.card_count,
          completed_lessons: data.completed_lessons,
          progress: data.progress,
          status: data.status,
          created_at: data.created_at,
        },
        ...prev,
      ]);
      setImportOpen(false);
      setImportFile(null);
      setPasteText("");
      setImportTitle("");
      showToast(`主题「${data.topic}」已加入信息流`, "success");
      window.location.href = "/";
    } catch (err) {
      setImportError(err instanceof Error ? err.message : "导入失败");
    } finally {
      setImporting(false);
    }
  }

  async function submitGoal(text?: string) {
    const value = (text || goal).trim();
    if (!value) {
      showToast("先写一个你想学的主题", "info");
      return;
    }
    setGoal(value);
    setLoading(true);
    setError("");
    try {
      const data = await request<GoalResponse>("/learning/goal", {
        method: "POST",
        body: JSON.stringify({ goal: value }),
      });
      setResult(data);
      showToast(data.message, data.covered ? "success" : "info");
      if (data.covered) void loadDashboard();
      try {
        const gen = await request<{ subtopics: Array<{ name: string }> }>("/learning/topic/expand", {
          method: "POST",
          body: JSON.stringify({ goal: value, count: 4 }),
        });
        const fresh = await request<typeof nextStep>("/learning/next-step");
        setNextStep(fresh);
        void loadTopic();
        showToast(`${gen.subtopics.length} 个小关卡已生成，回首页就能刷到`, "success");
      } catch {
        showToast("暂时无法细分成小关卡：先在 /setup 配置模型 Key", "info");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "目标解析失败");
    } finally {
      setLoading(false);
    }
  }

  async function review(nodeId: string, name: string) {
    setReviewing(nodeId);
    try {
      const data = await request<{ message: string; score: number }>("/learning/review", {
        method: "POST",
        body: JSON.stringify({ node_id: nodeId }),
      });
      showToast(`${name}：${data.message}`, "success");
      await loadDashboard();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "复习失败", "error");
    } finally {
      setReviewing(null);
    }
  }

  async function reactPost(id: string, kind: "like" | "collect") {
    try {
      const data = await request<{ counts: Counts }>(`/posts/${id}/reactions`, {
        method: "POST",
        body: JSON.stringify({ kind }),
      });
      setResult((prev) =>
        prev
          ? {
              ...prev,
              posts: prev.posts.map((post): PostCardData =>
                post.id === id ? { ...post, counts: data.counts } : post,
              ),
            }
          : prev,
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "操作失败", "error");
    }
  }

  const due = dashboard?.due_reviews || [];

  useEffect(() => {
    let cancelled = false;
    if (!request) return undefined;
    request<{
      done: boolean;
      node: { slug: string; name: string; domain: string } | null;
      reason: string;
      path: Array<{ slug: string; name: string; status: string; score: number }>;
      post: { id: string; title: string } | null;
      mastered: number;
      total: number;
    }>("/learning/next-step")
      .then((data) => {
        if (!cancelled) setNextStep(data);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [request]);

  const loadTopic = useCallback(async () => {
    try {
      const info = await request<typeof topicInfo>("/learning/topic");
      setTopicInfo(info);
      if (info?.active_topic) setGoal((prev) => prev || info.active_topic);
      if (info?.active_topic) {
        const plan = await request<{ topic: string; stages: Array<{ name: string; goal: string; status: string; done: number; total: number }> }>(
          `/learning/roadmap?topic=${encodeURIComponent(info.active_topic)}`,
        );
        setRoadmap(plan);
      } else {
        setRoadmap(null);
      }
    } catch {
      setTopicInfo(null);
      setRoadmap(null);
    }
  }, [request]);

  useEffect(() => {
    void loadTopic();
  }, [loadTopic]);

  useEffect(() => {
    let cancelled = false;
    request<{ nodes: Array<{ id: string; slug: string; name: string; domain: string; score: number; post_id: string | null }>; edges: Array<{ from: string; to: string; relation: string }> }>("/learning/graph")
      .then((data) => { if (!cancelled) setGraph(data); })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, [request]);

  async function skipCurrent() {
    if (!nextStep?.node || !graph) return;
    const target = graph.nodes.find((node) => node.slug === nextStep.node?.slug);
    if (!target) return;
    try {
      await request("/learning/skip", { method: "POST", body: JSON.stringify({ node_id: target.id }) });
      const fresh = await request<typeof nextStep>("/learning/next-step");
      setNextStep(fresh);
    } catch {
      // 跳过失败不阻塞
    }
  }

  async function generateCards() {
    const topic = goal.trim() || "通用知识";
    try {
      const data = await request<{ count: number }>("/content/generate", {
        method: "POST",
        body: JSON.stringify({ topic, count: 3 }),
      });
      showToast(`${data.count} 张 AI 卡片已生成`, "success");
      await request<DashboardData>("/learning/dashboard").then(setDashboard).catch(() => undefined);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "生成失败（需要先配置模型 Key）", "error");
    }
  }

  async function startStage(stageName: string) {
    if (!topicInfo?.active_topic) return;
    setStageBusy(stageName);
    try {
      await request("/learning/topic/expand", {
        method: "POST",
        body: JSON.stringify({ goal: topicInfo.active_topic, stage: stageName, count: 3 }),
      });
      const fresh = await request<typeof nextStep>("/learning/next-step");
      setNextStep(fresh);
      await loadTopic();
      showToast(`${stageName} 已生成`, "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "生成失败", "error");
    } finally {
      setStageBusy("");
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      {roadmap?.stages.length ? (
        <div className="mb-4 rounded-card border border-line bg-surface p-4 shadow-soft">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-semibold text-primary">完整路线</span>
            <span className="text-[10px] text-muted">
              {roadmap.stages.length} 个阶段 · {roadmap.stages.filter((s) => s.status === "mastered").length} 已通关
            </span>
            <Button size="sm" variant="ghost" className="ml-auto" onClick={() => setRoadmapOpen((v) => !v)}>
              {roadmapOpen ? "收起" : "展开全部"}
            </Button>
          </div>
          <div className="mt-2 space-y-1">
            {(roadmapOpen ? roadmap.stages : roadmap.stages.slice(0, 5)).map((stage) => (
              <div key={stage.name} className="flex items-center gap-2 rounded-xl border border-line/60 px-2 py-1.5 text-[11px]">
                <span className={stage.status === "mastered" ? "text-success" : stage.status === "current" ? "text-primary" : stage.status === "locked" ? "text-muted" : "text-muted"}>
                  {stage.status === "mastered" ? "✓" : stage.status === "current" ? "▶" : stage.status === "locked" ? "🔒" : "○"}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="font-semibold">{stage.name}</span>
                  {stage.total ? <span className="ml-1 text-muted">{stage.done}/{stage.total}</span> : null}
                  <span className="ml-1 text-muted">{stage.goal}</span>
                </span>
                {stage.status === "mastered" ? (
                  <span className="text-success">已通关</span>
                ) : stage.status === "locked" ? (
                  <span className="text-muted">先过前一阶</span>
                ) : (
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={stageBusy !== ""}
                    onClick={() => void startStage(stage.name)}
                  >
                    {stageBusy === stage.name ? "生成中" : stage.total ? "继续这一阶" : "开始这一阶"}
                  </Button>
                )}
              </div>
            ))}
          </div>
          <p className="mt-2 text-[10px] text-muted">
            前一阶段全部 ≥70 才解锁下一阶；内容按需生成，不会一次烧光额度。
          </p>
        </div>
      ) : null}

      {topicInfo?.active_topic ? (
        <div className="mb-4 rounded-card border border-line bg-surface p-4 shadow-soft">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-semibold text-primary">当前主题</span>
            <span className="text-sm font-semibold">{topicInfo.active_topic}</span>
            <span className="ml-auto text-[10px] text-muted">
              {topicInfo.mastered}/{topicInfo.total} 已掌握
            </span>
          </div>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-surface-2">
            <div
              className="h-full rounded-full bg-primary transition-all"
              style={{ width: `${topicInfo.total ? Math.round((topicInfo.mastered / topicInfo.total) * 100) : 0}%` }}
            />
          </div>
          <div className="mt-3 space-y-1">
            {topicInfo.subtopics.map((item) => (
              <div key={item.slug} className="flex items-center gap-2 rounded-xl border border-line/60 px-2 py-1.5 text-[11px]">
                <span className={item.status === "mastered" ? "text-success" : item.status === "current" ? "text-primary" : "text-muted"}>
                  {item.status === "mastered" ? "✓" : item.status === "current" ? "▶" : "🔒"}
                </span>
                <span className="min-w-0 flex-1 truncate">{item.name}</span>
                <span className="text-muted">{item.score}/70</span>
                <span className="text-muted">{item.quiz_count} 题</span>
                {item.status === "locked" ? (
                  <span className="text-muted">先过前一关</span>
                ) : (
                  <>
                    {item.post_id ? (
                      <Link href={`/post/${item.post_id}`} className="text-primary underline-offset-2 hover:underline">读卡</Link>
                    ) : null}
                    <Link href={`/quiz/${item.slug}`} className="text-primary underline-offset-2 hover:underline">小测</Link>
                  </>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {nextStep ? (
        <div className="mb-4 rounded-card border border-primary/20 bg-primary-soft/40 p-4 shadow-soft">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-semibold text-primary">下一步</span>
            <span className="text-[10px] text-muted">
              掌握度 {nextStep.mastered}/{nextStep.total}
            </span>
          </div>
          {nextStep.node ? (
            <>
              <p className="mt-1 text-base font-semibold">{nextStep.node.name}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted">{nextStep.reason}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {nextStep.post ? (
                  <Button asChild size="sm">
                    <Link href={`/post/${nextStep.post.id}`}>先读这张卡</Link>
                  </Button>
                ) : null}
                <Button asChild size="sm" variant="outline">
                  <Link href={`/quiz/${nextStep.node.slug}`}>做这一关的小测</Link>
                </Button>
              </div>
            </>
          ) : (
            <p className="mt-1 text-sm text-muted">{nextStep.reason}</p>
          )}
          {nextStep.path?.length ? (
            <div className="mt-2">
              <p className="mb-1 text-[10px] font-semibold text-muted">子主题（点一下进入小测）</p>
              <div className="flex flex-wrap gap-1">
                {nextStep.path.map((item) => (
                  <Link
                    key={item.slug}
                    href={`/quiz/${item.slug}`}
                    className="rounded-full bg-surface-2 px-2 py-0.5 text-[10px] text-muted transition hover:bg-primary-soft hover:text-primary"
                  >
                    {item.status === "mastered" ? "✓ " : item.status === "current" ? "▶ " : ""}
                    {item.name}
                  </Link>
                ))}
              </div>
            </div>
          ) : null}
          {nextStep.node ? (
            <button type="button" onClick={() => void skipCurrent()} className="mt-2 text-[11px] text-muted underline-offset-2 hover:underline">
              这次先跳过（14 天内不再推）
            </button>
          ) : null}
        </div>
      ) : null}
      <header>
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">Learn</p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">{t("给自己定一个学习目标", "Set a learning goal")}</h1>
        <p className="mt-1 text-sm text-muted">
          {t("说一句人话就行。系统会拆成知识点、补前置、按你的进度推荐下一篇。", "Say it in plain words. We split it into nodes, fill prerequisites, and recommend the next card.")}
        </p>
      </header>

      {graph ? (
        <div className="mt-4 rounded-card border border-line bg-surface p-4 shadow-soft">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold">学习路线</p>
            <span className="text-[10px] text-muted">绿色=已掌握 · 黄色=在学 · 灰色=未开始</span>
          </div>
          {Array.from(new Set(graph.nodes.map((node) => node.domain))).map((domain) => (
            <div key={domain} className="mt-3">
              <p className="text-[11px] font-semibold text-muted">{domain}</p>
              <div className="mt-1 flex flex-wrap gap-1">
                {graph.nodes
                  .filter((node) => node.domain === domain)
                  .sort((a, b) => b.score - a.score)
                  .map((node) => {
                    const cls =
                      node.score >= 70
                        ? "bg-success/15 text-success"
                        : node.score > 0
                          ? "bg-warning/15 text-warning"
                          : "bg-surface-2 text-muted";
                    return node.post_id ? (
                      <Link
                        key={node.id}
                        href={`/post/${node.post_id}`}
                        className={`rounded-full px-2 py-0.5 text-[10px] ${cls}`}
                      >
                        {node.score >= 70 ? "✓ " : ""}
                        {node.name}
                      </Link>
                    ) : (
                      <span key={node.id} className={`rounded-full px-2 py-0.5 text-[10px] ${cls}`}>
                        {node.name}
                      </span>
                    );
                  })}
              </div>
            </div>
          ))}
        </div>
      ) : null}

      <div className="mt-5 rounded-card border border-line bg-surface p-4 shadow-soft sm:p-5">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Compass size={16} className="text-primary" /> {t("你现在想学什么？", "What do you want to learn?")}
        </div>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <input
            value={goal}
            onChange={(event) => setGoal(event.target.value)}
            placeholder="例如：我想学习计算机科学"
            maxLength={200}
            className="h-11 flex-1 rounded-full border border-line bg-surface-2/60 px-4 text-sm outline-none transition placeholder:text-muted/70 focus:border-primary"
            onKeyDown={(event) => {
              if (event.key === "Enter") void submitGoal();
            }}
          />
          <Button className="h-11" disabled={loading} onClick={() => void submitGoal()}>
            {loading ? <RefreshCw size={15} className="animate-spin" /> : <Sparkles size={15} />}
            {loading ? t("生成计划", "Planning") : t("生成学习计划", "Build a plan")}
          </Button>
          <Button variant="outline" className="h-11" onClick={() => void generateCards()}>
            <Sparkles size={15} /> {t("AI 生成 3 张卡", "Generate 3 cards")}
          </Button>
        </div>

        {dashboard?.profile.goal ? (
          <p className="mt-2 text-[11px] text-muted">当前目标：{dashboard.profile.goal}</p>
        ) : null}

        <div className="no-scrollbar mt-3 flex gap-2 overflow-x-auto pb-1">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => void submitGoal(example)}
              className="shrink-0 rounded-full border border-line bg-surface px-3 py-1.5 text-[11px] text-muted transition hover:border-primary/40 hover:text-ink"
            >
              {example}
            </button>
          ))}
        </div>
      </div>

      <section className="mt-5 rounded-card border border-line bg-surface p-4 shadow-soft sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <FileUp size={16} className="text-primary" />
          <h2 className="text-lg font-bold">{t("我的书", "My books")}</h2>
          <span className="text-[11px] text-muted">{t("导入一本书", "Import a book")} → 书名变成可刷主题</span>
          <Button size="sm" className="ml-auto" onClick={() => setImportOpen(true)}>
            <FileUp size={14} /> 导入一本书
          </Button>
        </div>
        {materials.length === 0 ? (
          <p className="mt-3 rounded-xl border border-dashed border-line bg-surface-2/40 p-3 text-xs text-muted">
            把自己的课本、讲义或笔记导进来。书名会成为信息流里的新主题，靠刷卡片学习。
          </p>
        ) : (
          <div className="mt-3 space-y-2">
            {materials.map((material) => (
              <div key={material.id} className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface-2/40 p-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold">{material.title}</p>
                  <p className="mt-1 text-[10px] text-muted">
                    {material.card_count} 张卡片 · 主题「{material.topic}」
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={material.card_count === 0}
                  onClick={() => void enterBook(material.topic)}
                >
                  {material.card_count === 0 ? "请重新导入" : "刷这本书"}
                </Button>
              </div>
            ))}
          </div>
        )}
      </section>

      {error ? (
        <div className="mt-4">
          <ErrorState message={error} onRetry={() => void submitGoal()} />
        </div>
      ) : null}

      {due.length > 0 ? (
        <section className="mt-5 rounded-card border border-accent/30 bg-accent-soft/50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-accent">
            <CalendarClock size={16} /> 今天先复习 {due.length} 个知识点
          </div>
          <p className="mt-1 text-xs text-muted">不用一次做完，点一个开始就好。</p>
          <div className="mt-3 space-y-2">
            {due.slice(0, 4).map((node) => (
              <div key={node.node_id} className="flex items-center gap-2 rounded-xl bg-surface p-2.5">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{node.name}</p>
                  <p className="text-[10px] text-muted">
                    掌握度 {node.score} · {EVIDENCE_LABEL[node.evidence_level] || node.evidence_level}
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={reviewing === node.node_id}
                  onClick={() => void review(node.node_id, node.name)}
                >
                  {reviewing === node.node_id ? "记录中" : "复习"}
                </Button>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {result ? (
        <section className="mt-6">
          {result.covered ? (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="primary">{result.domain}</Badge>
                <Badge tone={result.ai.offline ? "warning" : "success"}>
                  {result.ai.offline ? "离线引擎规划" : `${result.ai.provider} 规划`}
                </Badge>
                <span className="text-xs text-muted">{result.reason}</span>
              </div>
              <h2 className="mt-3 text-lg font-bold">你的入门路径</h2>
              <div className="mt-3 space-y-2">
                {result.nodes.map((node, index) => (
                  <div key={node.node_id} className="flex items-start gap-3 rounded-card border border-line bg-surface p-4 shadow-soft">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary-soft text-sm font-bold text-primary">
                      {index + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-semibold">{node.name}</p>
                        <Badge tone="outline">{node.difficulty} 星</Badge>
                        {node.score > 0 ? <Badge tone="success">掌握度 {node.score}</Badge> : null}
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-muted">{node.summary}</p>
                      {node.score > 0 ? <Progress value={node.score} className="mt-2 h-1.5" /> : null}
                    </div>
                  </div>
                ))}
              </div>

              {result.posts.length > 0 ? (
                <>
                  <div className="mt-5 flex items-center justify-between">
                    <h2 className="text-lg font-bold">先刷这几篇</h2>
                    <Link href="/" className="text-xs text-primary">
                      去首页 <ArrowRight size={12} className="inline" />
                    </Link>
                  </div>
                  <div className="masonry mt-3">
                    {result.posts.map((post, index) => (
                      <PostCard key={post.id} post={post} index={index} onReact={reactPost} />
                    ))}
                  </div>
                </>
              ) : null}
            </>
          ) : (
            <div className="rounded-card border border-line bg-surface p-5 shadow-soft">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <BookOpen size={16} className="text-primary" /> 这个领域还没覆盖
              </div>
              <p className="mt-1.5 text-sm leading-relaxed text-muted">{result.message}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {result.suggestions.map((item) => (
                  <button
                    key={item}
                    type="button"
                    onClick={() => void submitGoal(`我想学习${item}`)}
                    className="rounded-full border border-line bg-surface-2 px-3 py-1.5 text-xs transition hover:border-primary/40"
                  >
                    {item}
                  </button>
                ))}
              </div>
              <p className="mt-3 text-[11px] text-muted">
                MVP 先保证 6 个领域的质量，不会为了覆盖而编造课程。
              </p>
            </div>
          )}
        </section>
      ) : !loading ? (
        <div className="mt-6">
          <EmptyState
            title={t("还没生成计划", "No plan yet")}
            description="在上面输入一个主题，或点一个示例。计划会保存到「我的」。"
          />
          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            {[
              { icon: Target, title: t("拆知识点", "Split into nodes"), text: "把大目标拆成 3-6 个可学节点" },
              { icon: Sparkles, title: t("配帖子", "Match cards"), text: "按难度和前置推荐入门内容" },
              { icon: CalendarClock, title: t("安排复习", "Schedule review"), text: "用测验与间隔复习推进掌握" },
            ].map((item) => (
              <div key={item.title} className="rounded-card border border-line bg-surface p-4">
                <item.icon size={18} className="text-primary" />
                <p className="mt-2 text-sm font-semibold">{item.title}</p>
                <p className="mt-1 text-xs text-muted">{item.text}</p>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      <Dialog open={importOpen} onOpenChange={setImportOpen}>
        <DialogContent>
          <DialogTitle>导入一本书</DialogTitle>
          <DialogDescription>
            只填写书名和文件。导入后书名会成为信息流里的新主题，书里的内容变成一张张可刷卡片。
          </DialogDescription>
          <div className="mt-4 space-y-3">
            <label className="block rounded-2xl border border-dashed border-line bg-surface-2/40 p-4 text-center">
              <FileUp size={22} className="mx-auto text-primary" />
              <p className="mt-2 text-sm font-medium">{importFile ? importFile.name : "选择这本书的文件"}</p>
              <p className="mt-1 text-[11px] text-muted">.txt / .md / .pdf · 最多 5MB</p>
              <input
                type="file"
                accept=".txt,.md,.pdf,text/plain,text/markdown,application/pdf"
                className="mt-2 block w-full text-xs text-muted file:mr-2 file:rounded-full file:border-0 file:bg-primary-soft file:px-3 file:py-1.5 file:text-primary"
                onChange={(event) => setImportFile(event.target.files?.[0] || null)}
              />
            </label>
            <div className="flex items-center gap-2 text-[11px] text-muted">
              <span className="h-px flex-1 bg-line" /> 或者直接粘贴 <span className="h-px flex-1 bg-line" />
            </div>
            <textarea
              value={pasteText}
              onChange={(event) => setPasteText(event.target.value)}
              rows={6}
              placeholder="把书里的文字粘贴到这里…"
              className="w-full resize-none rounded-xl border border-line bg-surface-2/50 p-3 text-sm outline-none focus:border-primary"
            />
            <input
              value={importTitle}
              onChange={(event) => setImportTitle(event.target.value)}
              placeholder="书名，例如：计算机基础"
              maxLength={200}
              className="h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
            />
            {importError ? <p className="text-xs text-danger">{importError}</p> : null}
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setImportOpen(false)}>
                取消
              </Button>
              <Button disabled={importing} onClick={() => void importMaterial()}>
                {importing ? <RefreshCw size={14} className="animate-spin" /> : <FileUp size={14} />}
                {importing ? "生成主题中" : "导入并生成主题"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
