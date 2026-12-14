"use client";

import { RefreshCw, Sparkles, Timer, WifiOff } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { PullToRefresh } from "@/components/feed/pull-to-refresh";
import { PostCard } from "@/components/feed/post-card";
import { SearchBar } from "@/components/feed/search-bar";
import { TopicChips } from "@/components/feed/topic-chips";
import { useApp } from "@/components/providers/app-provider";
import { useI18n } from "@/lib/i18n";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FeedSkeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/state";
import type {
  Counts,
  FeedResponse,
  LearningPulse,
  PostCardData,
  ProfilePayload,
  ScrollSignal,
  SignalItemPayload,
  TopicCount,
} from "@/lib/types";

export default function FeedPage() {
  const { request, paceMode, showToast, token } = useApp();
  const { t } = useI18n();
  const [items, setItems] = useState<PostCardData[]>([]);
  const [topics, setTopics] = useState<TopicCount[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [ai, setAi] = useState<FeedResponse["ai"] | null>(null);
  const [pulse, setPulse] = useState<LearningPulse | null>(null);
  const [topic, setTopic] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [continued, setContinued] = useState(false);
  const sentinel = useRef<HTMLDivElement | null>(null);
  const seq = useRef(0);
  const queue = useRef<SignalItemPayload[]>([]);
  const sessionId = useRef("");
  const topicInitialized = useRef(false);

  useEffect(() => {
    sessionId.current = `s-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(search.trim()), 350);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    setContinued(false);
  }, [topic, query]);

  const loadFirst = useCallback(async () => {
    const current = ++seq.current;
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ limit: "12" });
      if (topic) params.set("topic", topic);
      if (query) params.set("q", query);
      const data = await request<FeedResponse>(`/feed?${params.toString()}`);
      if (current !== seq.current) return;
      setItems(data.items);
      setTopics(data.topics);
      setNextCursor(data.next_cursor);
      setAi(data.ai);
      setPulse(data.pulse);
      if (!topicInitialized.current) {
        topicInitialized.current = true;
        if (data.active_topic) setTopic(data.active_topic);
      }
    } catch (err) {
      if (current !== seq.current) return;
      setError(err instanceof Error ? err.message : "加载失败");
    } finally {
      if (current === seq.current) setLoading(false);
    }
  }, [request, topic, query]);

  useEffect(() => {
    void loadFirst();
  }, [loadFirst]);

  const loadMore = useCallback(async () => {
    if (!nextCursor || loadingMore || loading) return;
    setLoadingMore(true);
    try {
      const params = new URLSearchParams({ limit: "12", cursor: nextCursor });
      if (topic) params.set("topic", topic);
      if (query) params.set("q", query);
      const data = await request<FeedResponse>(`/feed?${params.toString()}`);
      setItems((prev) => {
        const ids = new Set(prev.map((item) => item.id));
        return [...prev, ...data.items.filter((item) => !ids.has(item.id))];
      });
      setNextCursor(data.next_cursor);
      setAi(data.ai);
      setPulse(data.pulse);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "加载更多失败", "error");
    } finally {
      setLoadingMore(false);
    }
  }, [nextCursor, loadingMore, loading, request, topic, query, showToast]);

  const loadMoreRef = useRef(loadMore);
  useEffect(() => {
    loadMoreRef.current = loadMore;
  }, [loadMore]);

  const sendKeepalive = useCallback(
    (batch: SignalItemPayload[]) => {
      if (!token || batch.length === 0) return;
      void fetch("/api/feed/signals", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ session_id: sessionId.current, items: batch }),
        keepalive: true,
      }).catch(() => undefined);
    },
    [token],
  );

  const flush = useCallback(
    async (keepalive = false) => {
      const batch = queue.current.splice(0, 50);
      if (batch.length === 0) return;
      if (keepalive) {
        sendKeepalive(batch);
        return;
      }
      try {
        const data = await request<{ pulse: LearningPulse }>("/feed/signals", {
          method: "POST",
          body: JSON.stringify({ session_id: sessionId.current, items: batch }),
        });
        setPulse(data.pulse);
      } catch {
        queue.current.unshift(...batch);
      }
    },
    [request, sendKeepalive],
  );

  const flushRef = useRef(flush);
  useEffect(() => {
    flushRef.current = flush;
  }, [flush]);

  const handleSignal = useCallback(
    (signal: ScrollSignal) => {
      queue.current.push({
        post_id: signal.postId,
        visible_ms: signal.visibleMs,
        max_ratio: signal.maxRatio,
        opened: signal.opened,
        position: signal.position,
        scroll_speed: signal.scrollSpeed,
      });
      if (signal.opened) {
        sendKeepalive(queue.current.splice(0, 50));
      } else if (queue.current.length >= 6) {
        void flushRef.current();
      }
    },
    [sendKeepalive],
  );

  useEffect(() => {
    const interval = window.setInterval(() => {
      if (queue.current.length > 0) void flushRef.current();
    }, 9000);
    const flushOnHide = () => {
      if (queue.current.length > 0) void flushRef.current(true);
    };
    const onVisibility = () => {
      if (document.visibilityState === "hidden") flushOnHide();
    };
    window.addEventListener("pagehide", flushOnHide);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.clearInterval(interval);
      window.removeEventListener("pagehide", flushOnHide);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  useEffect(() => {
    const node = sentinel.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) void loadMoreRef.current();
      },
      { rootMargin: "500px 0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [nextCursor]);

  const refresh = useCallback(async () => {
    setContinued(false);
    await flushRef.current();
    await loadFirst();
  }, [loadFirst]);

  async function react(id: string, kind: "like" | "collect", active: boolean) {
    try {
      const data = await request<{ active: boolean; liked: boolean; collected: boolean; counts: Counts }>(
        `/posts/${id}/reactions`,
        { method: "POST", body: JSON.stringify({ kind }) },
      );
      setItems((prev) =>
        prev.map((item) =>
          item.id === id
            ? {
                ...item,
                liked: data.liked,
                collected: data.collected,
                counts: data.counts,
              }
            : item,
        ),
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "操作失败", "error");
    }
  }

  async function changeTopic(next: string | null) {
    try {
      await request<ProfilePayload>("/auth/preferences", {
        method: "PUT",
        body: JSON.stringify({ active_topic: next }),
      });
      setTopic(next);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "切换方向失败", "error");
    }
  }

  const visibleItems = paceMode === "slow" && !continued ? items.slice(0, 6) : items;
  const hiddenCount = items.length - visibleItems.length;

  return (
    <PullToRefresh onRefresh={refresh}>
      <section className="mb-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">For you</p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">{t("今天想刷点什么？", "What do you want to learn today?")}</h1>
            <p className="mt-1 text-sm text-muted">{t("每篇 2-3 分钟 · 一屏一个清晰主题 · 不想学就随时停下", "2-3 minutes a card · one clear idea per screen · stop whenever")}</p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("刷新推荐", "Refresh suggestions")}
            disabled={loading}
            onClick={() => void refresh()}
          >
            <RefreshCw size={18} className={loading ? "animate-spin" : ""} />
          </Button>
        </div>

        <div className="mt-4 flex flex-col gap-2.5">
          <SearchBar value={search} onChange={setSearch} />
          <div className="flex flex-wrap items-center gap-2">
            {ai ? (
              <Badge tone={ai.offline ? "warning" : "success"} className="gap-1.5">
                {ai.offline ? <WifiOff size={11} /> : <Sparkles size={11} />}
                {ai.offline ? t("离线引擎（未配置模型）", "Offline engine (no model configured)") : `${ai.provider} ${t("在线", "online")}`}
              </Badge>
            ) : null}
            {paceMode === "slow" ? (
              <Badge tone="primary" className="gap-1">
                <Timer size={11} /> {t("慢刷模式", "Slow mode")}
              </Badge>
            ) : null}
            <span className="text-[11px] text-muted">{t("AI 内容与 AI 互动均有标注", "AI content and AI replies are labeled")}</span>
          </div>
        </div>
      </section>

      <div className="mb-4">
        <TopicChips topics={topics} active={topic} onChange={(next) => void changeTopic(next)} />
        {topic ? (
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
            <Badge tone="primary">{t("方向已锁定：", "Locked to: ")}{topic}</Badge>
            <button
              type="button"
              onClick={() => void changeTopic(null)}
              className="text-muted underline-offset-2 transition hover:text-ink hover:underline"
            >
              {t("解除，回到全部", "clear and go back to all")}
            </button>
          </div>
        ) : (
          <p className="mt-2 text-[11px] text-muted">{t("选一个主题后，学习方向会锁定；点「全部」才跨领域。", "Picking a topic locks your direction; tap All to go cross-domain.")}</p>
        )}
      </div>

      <PulseStrip pulse={pulse} />

      {loading ? (
        <FeedSkeleton />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void loadFirst()} />
      ) : items.length === 0 ? (
        <EmptyState
          title={query ? "没有搜到这篇知识" : "这个主题还没有内容"}
          description={query ? t("换个关键词，或把这个主题变成学习目标，让 AI 来规划。", "Try another keyword, or turn this topic into a goal and let AI plan it.") : t("先看看全部主题，或输入你想学的内容。", "Browse all topics, or type what you want to learn.")}
          action={{ label: t("去学习页生成", "Generate in Learn"), onClick: () => { window.location.href = "/learn"; } }}
        />
      ) : (
        <>
          <div className="masonry">
            {visibleItems.map((item, index) => (
              <PostCard key={item.id} post={item} index={index} onReact={react} onSignal={handleSignal} />
            ))}
          </div>

          {hiddenCount > 0 ? (
            <div className="mt-5 rounded-card border border-line bg-surface p-6 text-center shadow-soft">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary-soft text-primary">
                <Timer size={22} />
              </div>
              <p className="text-base font-semibold">{t("先停一下，已经刷了 6 篇", "Pause for a moment — 6 cards in")}</p>
              <p className="mt-1 text-sm text-muted">{t("还有 ", "")}{hiddenCount}{t(" 篇在等你，不着急。休息一下再继续，记得更牢。", " more are waiting. Take a break; it sticks better.")}</p>
              <div className="mt-4 flex justify-center gap-3">
                <Button onClick={() => setContinued(true)}>{t("继续刷", "Keep scrolling")}</Button>
                <Button variant="outline" onClick={() => { window.location.href = "/learn"; }}>
                  {t("去定个目标", "Set a goal")}
                </Button>
              </div>
            </div>
          ) : null}

          <div ref={sentinel} className="h-10" aria-hidden />
          {loadingMore ? (
            <div className="flex items-center justify-center py-4 text-sm text-muted">
              <RefreshCw size={15} className="mr-2 animate-spin" /> 加载下一批
            </div>
          ) : nextCursor ? null : (
            <div className="py-8 text-center text-sm text-muted">{t("到底了。换主题或搜索，还能继续刷。", "That is all for now. Switch topics or search to keep going.")}</div>
          )}
          {hiddenCount > 0 ? null : <div className="h-2" />}
        </>
      )}
    </PullToRefresh>
  );
}

function PulseStrip({ pulse }: { pulse: LearningPulse | null }) {
  const { t } = useI18n();
  if (!pulse) return null;
  const low = pulse.signal_count < 3;
  return (
    <div className="mb-4 rounded-card border border-primary/20 bg-primary-soft/40 p-3.5 shadow-soft">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary">
          <Sparkles size={14} /> {t("AI 观察", "AI observation")}
        </span>
        <Badge tone={low ? "warning" : "success"} className="text-[10px]">
          {low ? "样本还不够" : `${pulse.signal_count} 个刷动信号`}
        </Badge>
        <Badge tone="outline" className="text-[10px]">
          {t("难度", "Level")} {pulse.difficulty_target} 星
        </Badge>
        <Badge tone="outline" className="text-[10px]">
          {pulse.pace_label}
        </Badge>
        {pulse.focus_topic ? (
          <Badge tone="primary" className="text-[10px]">
            {pulse.focus_topic}
          </Badge>
        ) : null}
      </div>
      <p className="mt-2 text-xs leading-relaxed">{pulse.summary}</p>
      <p className="mt-1 text-[10px] leading-relaxed text-muted">
        {pulse.mastery_note} · {pulse.hint}
      </p>
    </div>
  );
}
