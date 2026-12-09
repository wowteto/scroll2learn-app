"use client";

import {
  ArrowLeft,
  Bookmark,
  BookOpen,
  Brain,
  CheckCircle2,
  ChevronDown,
  Clock,
  ExternalLink,
  Flag,
  Heart,
  Link2,
  ListChecks,
  MessageCircle,
  RefreshCw,
  Sparkles,
  Target,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Comments } from "@/components/post/comments";
import { QuizCard } from "@/components/post/quiz-card";
import { useApp } from "@/components/providers/app-provider";
import { Cover } from "@/components/feed/cover";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { ErrorState } from "@/components/ui/state";
import type { Counts, PostDetailData } from "@/lib/types";
import { EVIDENCE_LABEL, cn, formatCount, timeAgo } from "@/lib/utils";

const TYPE_LABEL: Record<string, string> = {
  HOOK: "钩子帖",
  EXPLAIN: "知识解释",
  DEBATE: "观点讨论",
  ADVANCED: "进阶",
  REVIEW: "复习",
};

export function PostView({ id }: { id: string }) {
  const { request, showToast } = useApp();
  const [post, setPost] = useState<PostDetailData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(false);
  const [liked, setLiked] = useState(false);
  const [collected, setCollected] = useState(false);
  const [counts, setCounts] = useState<Counts | null>(null);
  const [savedScroll, setSavedScroll] = useState(0);
  const [showResume, setShowResume] = useState(false);
  const [mentionRequest, setMentionRequest] = useState(0);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState("wrong_source");
  const [reportDetail, setReportDetail] = useState("");
  const [reporting, setReporting] = useState(false);
  const viewed = useRef(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    request<PostDetailData>(`/posts/${id}`)
      .then((data) => {
        if (cancelled) return;
        setPost(data);
        setLiked(data.liked);
        setCollected(data.collected);
        setCounts(data.counts);
        const saved = Number(localStorage.getItem(`shuaxue_scroll_${id}`) || 0);
        if (saved > 260) {
          setSavedScroll(saved);
          setShowResume(window.scrollY < 120);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "帖子加载失败");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [id, request]);

  useEffect(() => {
    if (!post || viewed.current) return;
    viewed.current = true;
    const timer = setTimeout(() => {
      void request(`/posts/${post.id}/view`, { method: "POST", body: JSON.stringify({ progress: 0 }) }).catch(
        () => undefined,
      );
    }, 1200);
    return () => clearTimeout(timer);
  }, [post, request]);

  useEffect(() => {
    if (!post) return;
    const key = `shuaxue_scroll_${post.id}`;
    let ticking = false;
    const onScroll = () => {
      if (window.scrollY > 120) setShowResume(false);
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        localStorage.setItem(key, String(Math.round(window.scrollY)));
        ticking = false;
      });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [post]);

  async function react(kind: "like" | "collect") {
    if (!post) return;
    const next = kind === "like" ? !liked : !collected;
    if (kind === "like") setLiked(next);
    else setCollected(next);
    try {
      const data = await request<{ liked: boolean; collected: boolean; counts: Counts }>(
        `/posts/${post.id}/reactions`,
        { method: "POST", body: JSON.stringify({ kind }) },
      );
      setLiked(data.liked);
      setCollected(data.collected);
      setCounts(data.counts);
    } catch (err) {
      if (kind === "like") setLiked(!next);
      else setCollected(!next);
      showToast(err instanceof Error ? err.message : "操作失败", "error");
    }
  }

  function updateMastery(nodeId: string, score: number, evidence: string) {
    setPost((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        knowledge_nodes: prev.knowledge_nodes.map((node) =>
          node.id === nodeId
            ? { ...node, mastery: { ...(node.mastery || { next_review_at: null }), score, evidence_level: evidence } }
            : node,
        ),
      };
    });
  }

  async function submitReport() {
    if (!post) return;
    setReporting(true);
    try {
      await request(`/posts/${post.id}/report`, {
        method: "POST",
        body: JSON.stringify({ reason: reportReason, detail: reportDetail.trim() }),
      });
      setReportOpen(false);
      setReportDetail("");
      showToast("已提交，管理员会复核来源", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "提交失败", "error");
    } finally {
      setReporting(false);
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <div className="skeleton h-10 w-24 rounded-full" />
        <div className="skeleton aspect-[16/10] w-full rounded-card" />
        <div className="skeleton h-7 w-4/5" />
        <div className="skeleton h-4 w-full" />
        <div className="skeleton h-4 w-2/3" />
        <div className="skeleton h-32 w-full rounded-card" />
      </div>
    );
  }

  if (error || !post) {
    return (
      <div className="mx-auto max-w-3xl">
        <ErrorState message={error || "帖子不存在"} onRetry={() => window.location.reload()} />
        <div className="mt-3 text-center">
          <Link href="/" className="text-sm text-primary">
            回首页
          </Link>
        </div>
      </div>
    );
  }

  const paragraphs = post.body.split(/\n\n+/).filter(Boolean);
  const visibleParagraphs = expanded ? paragraphs : paragraphs.slice(0, 3);
  const providerLabel =
    post.ai.provider === "user-material"
      ? "来自你的教材 · 人工导入"
      : post.ai.provider === "seed-curated"
        ? "公共知识库 · 人工核对"
        : post.ai.provider === "offline-engine"
          ? "离线引擎生成"
          : `${post.ai.provider} · ${post.ai.model}`;
  const finalCounts = counts || post.counts;

  return (
    <article className="mx-auto max-w-3xl">
      <div className="mb-4 flex items-center justify-between gap-3">
        <Link href="/" className="inline-flex items-center gap-1.5 rounded-full py-1.5 pr-3 text-sm text-muted hover:text-ink">
          <ArrowLeft size={17} /> 回到信息流
        </Link>
        {showResume ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              window.scrollTo({ top: savedScroll, behavior: "smooth" });
              setShowResume(false);
            }}
          >
            <BookOpen size={14} /> 继续上次位置
          </Button>
        ) : null}
      </div>

      <Cover cover={post.cover} ratio="aspect-[16/10]" large />

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <Badge tone="primary">{post.topic}</Badge>
        <Badge tone="neutral">{TYPE_LABEL[post.type] || post.type}</Badge>
        <Badge tone="outline">
          {"●".repeat(Math.max(1, Math.min(4, post.difficulty)))}
          {"○".repeat(Math.max(0, 4 - post.difficulty))}
        </Badge>
        {post.reason ? (
          <span className="inline-flex items-center gap-1 text-[11px] text-muted">
            <Sparkles size={11} /> {post.reason}
          </span>
        ) : null}
      </div>

      <h1 className="mt-3 text-2xl font-bold leading-snug tracking-tight sm:text-[30px]">{post.title}</h1>
      <p className="mt-2 text-sm leading-relaxed text-muted">{post.summary}</p>

      <div className="mt-4 flex flex-wrap items-center gap-3 border-b border-line pb-4">
        <Avatar name={post.author.name} emoji={post.author.emoji} seed={post.author.key} size="md" isAi />
        <div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold">{post.author.name}</span>
            <Badge tone="ai" className="px-1.5 py-0.5 text-[9px]">
              {post.ai.generated ? "AI 博主" : "教材整理"}
            </Badge>
            <Badge tone="outline" className="px-1.5 py-0.5 text-[9px]">
              长期角色
            </Badge>
          </div>
          <p className="text-[11px] text-muted">
            {providerLabel} · {timeAgo(post.published_at)}
          </p>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-1">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setMentionRequest((prev) => prev + 1);
              document.getElementById("comments")?.scrollIntoView({ behavior: "smooth" });
            }}
          >
            <MessageCircle size={14} /> 和 TA 讨论
          </Button>
          <Button variant={liked ? "accent" : "outline"} size="sm" onClick={() => void react("like")}>
            <Heart size={14} className={liked ? "fill-white" : ""} />
            {formatCount(finalCounts.likes_real + finalCounts.likes_ai)}
          </Button>
          <Button variant={collected ? "primary" : "outline"} size="sm" onClick={() => void react("collect")}>
            <Bookmark size={14} className={collected ? "fill-primary-ink" : ""} />
            {collected ? "已收藏" : "收藏"}
          </Button>
        </div>
      </div>

      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted">
        <span>AI 互动 {finalCounts.likes_ai}</span>
        <span>真实用户点赞 {finalCounts.likes_real}</span>
        <span>AI 讨论 {finalCounts.comments_ai}</span>
        <span>真实评论 {finalCounts.comments_real}</span>
      </div>

      <div className="mt-6 rounded-card border border-primary/20 bg-primary-soft/60 p-4">
        <div className="flex items-center gap-2 text-sm font-semibold text-primary">
          <Target size={16} /> 这篇的学习目标
        </div>
        <p className="mt-1.5 text-sm leading-relaxed">{post.learn_goal}</p>
      </div>

      <div className="prose-study mt-6 text-[15px] leading-relaxed sm:text-base">
        {visibleParagraphs.map((paragraph, index) => (
          <p key={index}>{paragraph}</p>
        ))}
      </div>
      {paragraphs.length > 3 ? (
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="mt-1 inline-flex items-center gap-1 rounded-full bg-surface-2 px-3 py-1.5 text-xs font-medium text-muted transition hover:text-ink"
        >
          {expanded ? "收起，先看重点" : `展开全文（还有 ${paragraphs.length - 3} 段）`}
          <ChevronDown size={13} className={cn("transition", expanded && "rotate-180")} />
        </button>
      ) : null}

      {post.core_points.length > 0 ? (
        <div className="mt-7 rounded-card border border-line bg-surface p-5 shadow-soft">
          <div className="flex items-center gap-2">
            <ListChecks size={17} className="text-primary" />
            <h2 className="text-base font-bold">重点知识</h2>
            <span className="ml-auto text-[11px] text-muted">记住这几条就够</span>
          </div>
          <ul className="mt-3 space-y-2.5">
            {post.core_points.map((point, index) => (
              <li key={index} className="flex items-start gap-2.5 text-sm leading-relaxed">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary-soft text-[10px] font-bold text-primary">
                  {index + 1}
                </span>
                {point}
              </li>
            ))}
          </ul>
          {post.prerequisites.length > 0 ? (
            <div className="mt-4 border-t border-line pt-3">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">前置知识</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {post.prerequisites.map((item) => (
                  <Badge key={item} tone="outline">
                    {item}
                  </Badge>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {post.discussion_question ? (
        <div className="mt-5 rounded-card border border-accent/30 bg-accent-soft/60 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-accent">
            <Brain size={16} /> 讨论一下
          </div>
          <p className="mt-1.5 text-sm leading-relaxed">{post.discussion_question}</p>
        </div>
      ) : null}

      {post.knowledge_nodes.length > 0 ? (
        <section className="mt-7">
          <h2 className="text-lg font-bold">这篇对应的知识点</h2>
          <p className="mt-1 text-xs text-muted">阅读只算兴趣信号；测验和主动解释才会推进掌握度。</p>
          <div className="mt-3 space-y-3">
            {post.knowledge_nodes.map((node) => {
              const mastery = node.mastery;
              return (
                <div key={node.id} className="rounded-card border border-line bg-surface p-4 shadow-soft">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold">{node.name}</h3>
                    <Badge tone="outline">{node.domain}</Badge>
                    {mastery ? (
                      <Badge tone={mastery.score >= 80 ? "success" : mastery.score > 0 ? "primary" : "neutral"}>
                        {mastery.score} · {EVIDENCE_LABEL[mastery.evidence_level] || mastery.evidence_level}
                      </Badge>
                    ) : (
                      <Badge tone="neutral">未开始</Badge>
                    )}
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted">{node.summary}</p>
                  {mastery ? (
                    <div className="mt-2 flex items-center gap-2">
                      <Progress value={mastery.score} className="h-1.5" />
                      {mastery.next_review_at ? (
                        <span className="shrink-0 text-[10px] text-muted">
                          复习 {timeAgo(mastery.next_review_at)}
                        </span>
                      ) : null}
                    </div>
                  ) : null}
                  {node.quiz ? (
                    <div className="mt-3">
                      <QuizCard node={node} postId={post.id} onMastery={updateMastery} />
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        </section>
      ) : null}

      {post.sources.length > 0 ? (
        <section className="mt-7">
          <div className="flex items-center gap-2">
            <Link2 size={16} className="text-primary" />
            <h2 className="text-lg font-bold">参考来源</h2>
            <Button variant="ghost" size="sm" className="ml-auto" onClick={() => setReportOpen(true)}>
              <Flag size={13} /> 内容有误
            </Button>
          </div>
          <p className="mt-1 text-[10px] text-muted">链接可访问 ≠ 事实正确；核验只代表链接健康。</p>
          <div className="mt-3 space-y-2">
            {post.sources.map((source) => {
              const sourceStatus = source.url ? source.verification_status : "unverified";
              const sourceLabel = !source.url
                ? "来自你的教材"
                : sourceStatus === "reachable"
                  ? "链接可访问"
                  : sourceStatus === "blocked"
                    ? "站点限制自动核验"
                    : sourceStatus === "unreachable"
                      ? "打不开"
                      : "未核验";
              const sourceTone =
                !source.url
                  ? "outline"
                  : sourceStatus === "reachable"
                    ? "success"
                    : sourceStatus === "blocked"
                      ? "warning"
                      : sourceStatus === "unreachable"
                        ? "danger"
                        : "neutral";
              const inner = (
                <>
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-surface-2 text-muted">
                    {source.url ? <ExternalLink size={15} /> : <BookOpen size={15} />}
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium">{source.title}</p>
                    <p className="text-[11px] text-muted">{source.publisher} · {source.note}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <Badge tone={sourceTone} className="px-1.5 py-0.5 text-[9px]">{sourceLabel}</Badge>
                      {source.http_status ? <span className="text-[9px] text-muted">HTTP {source.http_status}</span> : null}
                      {source.verification_error ? <span className="text-[9px] text-muted">{source.verification_error}</span> : null}
                    </div>
                  </div>
                </>
              );
              if (source.url) {
                return (
                  <a
                    key={source.id}
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-start gap-3 rounded-2xl border border-line bg-surface p-3 transition hover:border-primary/40"
                  >
                    {inner}
                  </a>
                );
              }
              return (
                <div key={source.id} className="flex items-start gap-3 rounded-2xl border border-line bg-surface p-3">
                  {inner}
                </div>
              );
            })}
          </div>
        </section>
      ) : (
        <div className="mt-7 rounded-card border border-warning/30 bg-warning/10 p-3 text-xs text-warning">
          这篇暂无可靠来源，内容中的不确定部分请自行核查。
        </div>
      )}

      <div className="mt-8 flex items-center gap-2 rounded-card border border-line bg-surface p-4 text-xs text-muted">
        <CheckCircle2 size={15} className="text-success" />
        你已经读完正文。下一步：做上面的小测，或在讨论里用自己的话解释一次。
      </div>

      <Comments postId={post.id} host={post.author} mentionRequest={mentionRequest} onCounts={(next) => setCounts(next)} />

      <div className="mt-6 flex items-center justify-center gap-4 text-[11px] text-muted">
        <span className="flex items-center gap-1">
          <BookOpen size={12} /> 阅读 = 兴趣信号
        </span>
        <span className="flex items-center gap-1">
          <Clock size={12} /> 收藏 = 参与信号
        </span>
        <span className="flex items-center gap-1">
          <Brain size={12} /> 测验 = 理解证据
        </span>
      </div>

      <Dialog open={reportOpen} onOpenChange={setReportOpen}>
        <DialogContent>
          <DialogTitle>报告内容问题</DialogTitle>
          <DialogDescription>报告只对管理员可见；不会自动删除帖子。</DialogDescription>
          <div className="mt-4 space-y-3">
            <label className="block text-xs font-semibold">
              问题类型
              <select
                value={reportReason}
                onChange={(event) => setReportReason(event.target.value)}
                className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/60 px-3 text-sm outline-none focus:border-primary"
              >
                <option value="wrong_source">来源不对 / 打不开</option>
                <option value="factual_error">知识内容有误</option>
                <option value="outdated">内容过时</option>
                <option value="other">其他</option>
              </select>
            </label>
            <label className="block text-xs font-semibold">
              说明（可选）
              <textarea
                value={reportDetail}
                onChange={(event) => setReportDetail(event.target.value)}
                rows={4}
                maxLength={1000}
                placeholder="哪一句有问题？正确来源或证据是什么？"
                className="mt-1 w-full resize-none rounded-xl border border-line bg-surface-2/60 p-3 text-sm outline-none focus:border-primary"
              />
            </label>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setReportOpen(false)}>取消</Button>
              <Button disabled={reporting} onClick={() => void submitReport()}>
                <Flag size={14} /> {reporting ? "提交中" : "提交报告"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </article>
  );
}
