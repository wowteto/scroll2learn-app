"use client";

import { Bookmark, Heart, MessageCircle, Sparkles } from "lucide-react";
import Link from "next/link";
import { motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";

import { Cover } from "@/components/feed/cover";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import type { PostCardData, ScrollSignal } from "@/lib/types";
import { cn, formatCount } from "@/lib/utils";

const RATIOS = ["aspect-[4/5]", "aspect-square", "aspect-[3/4]", "aspect-[5/4]"];
const DEEP_CHECKPOINT_MS = 20000;

export function PostCard({
  post,
  index = 0,
  onReact,
  onSignal,
}: {
  post: PostCardData;
  index?: number;
  onReact: (id: string, kind: "like" | "collect", active: boolean) => void;
  onSignal?: (signal: ScrollSignal) => void;
}) {
  const [liked, setLiked] = useState(post.liked);
  const [collected, setCollected] = useState(post.collected);
  const ratio = RATIOS[(hashIndex(post.id) + index) % RATIOS.length];
  const totalLikes = post.counts.likes_real + post.counts.likes_ai;
  const cardRef = useRef<HTMLElement | null>(null);
  const signalRef = useRef(onSignal);
  const tapReporter = useRef<(() => void) | null>(null);
  const hasSignal = Boolean(onSignal);

  useEffect(() => {
    signalRef.current = onSignal;
  }, [onSignal]);

  useEffect(() => {
    const element = cardRef.current;
    if (!element || !hasSignal) return;

    let maxRatio = 0;
    let lastRatio = 0;
    let since = 0;
    let accumulated = 0;
    let deepSent = false;
    let speed = 0;
    let lastY = window.scrollY;
    let lastT = performance.now();
    const now = () => performance.now();

    const accumulate = () => {
      if (since) {
        accumulated += now() - since;
        since = now();
      }
    };

    const push = (opened = false, force = false) => {
      accumulate();
      const visibleMs = Math.round(accumulated);
      if (!force && visibleMs < 300) return;
      signalRef.current?.({
        postId: post.id,
        visibleMs,
        maxRatio,
        opened,
        position: index,
        scrollSpeed: Math.round(speed),
      });
      accumulated = 0;
      deepSent = false;
      if (opened) since = 0;
    };

    tapReporter.current = () => push(true, true);

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (!entry) return;
        lastRatio = entry.intersectionRatio;
        maxRatio = Math.max(maxRatio, lastRatio);
        const visible =
          entry.isIntersecting && lastRatio >= 0.5 && document.visibilityState === "visible";
        if (visible) {
          if (!since) since = now();
        } else {
          if (since) {
            accumulate();
            since = 0;
          }
          if (accumulated > 300) push(false, true);
        }
      },
      { threshold: [0, 0.25, 0.5, 0.75, 1] },
    );
    observer.observe(element);

    const tick = window.setInterval(() => {
      const t = now();
      const y = window.scrollY;
      speed = Math.abs(y - lastY) / Math.max(0.001, (t - lastT) / 1000);
      lastY = y;
      lastT = t;

      if (document.visibilityState !== "visible") {
        if (since) {
          accumulate();
          since = 0;
        }
        return;
      }
      accumulate();
      if (since && !deepSent && accumulated >= DEEP_CHECKPOINT_MS && maxRatio >= 0.5) {
        deepSent = true;
        signalRef.current?.({
          postId: post.id,
          visibleMs: Math.round(accumulated),
          maxRatio,
          opened: false,
          position: index,
          scrollSpeed: Math.round(speed),
        });
        accumulated = 0;
        since = now();
      }
    }, 250);

    const onVisibility = () => {
      if (document.visibilityState === "hidden") {
        if (since) {
          accumulate();
          since = 0;
        }
      } else if (lastRatio >= 0.5) {
        since = now();
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      observer.disconnect();
      window.clearInterval(tick);
      document.removeEventListener("visibilitychange", onVisibility);
      tapReporter.current = null;
      if (since) accumulate();
      if (accumulated > 300) {
        signalRef.current?.({
          postId: post.id,
          visibleMs: Math.round(accumulated),
          maxRatio,
          opened: false,
          position: index,
          scrollSpeed: Math.round(speed),
        });
      }
    };
  }, [post.id, index, hasSignal]);

  async function react(kind: "like" | "collect") {
    const next = kind === "like" ? !liked : !collected;
    if (kind === "like") setLiked(next);
    else setCollected(next);
    onReact(post.id, kind, next);
  }

  return (
    <motion.article
      ref={cardRef}
      initial={{ opacity: 0, y: 14 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-40px" }}
      transition={{ duration: 0.32, ease: [0.2, 0.8, 0.2, 1] }}
      className="group relative overflow-hidden rounded-card border border-line bg-surface p-2 shadow-soft transition-shadow hover:shadow-lift"
    >
      <Link
        href={`/post/${post.id}`}
        className="block"
        aria-label={post.title}
        onClick={() => tapReporter.current?.()}
      >
        <Cover cover={post.cover} ratio={ratio} />
      </Link>

      <div className="px-2 pb-2 pt-3">
        {post.reason ? (
          <div className="mb-2 flex items-start gap-1.5 rounded-xl bg-primary-soft/70 px-2 py-1.5 text-[11px] leading-snug text-primary">
            <Sparkles size={12} className="mt-0.5 shrink-0" />
            <span className="line-clamp-2">{post.reason}</span>
          </div>
        ) : null}

        <Link href={`/post/${post.id}`} onClick={() => tapReporter.current?.()}>
          <h3 className="line-clamp-3 text-[15px] font-semibold leading-snug tracking-tight">{post.title}</h3>
          <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-muted">{post.summary}</p>
        </Link>

        <div className="mt-2 rounded-xl border border-accent/20 bg-accent-soft/50 px-2.5 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-accent">💡 一句话重点</p>
          <p className="mt-0.5 line-clamp-2 text-[11px] font-medium leading-relaxed">{post.key_point}</p>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <Badge tone="outline">{post.topic}</Badge>
          <Badge tone="neutral">
            {"●".repeat(Math.max(1, Math.min(4, post.difficulty)))}
            {"○".repeat(Math.max(0, 4 - post.difficulty))}
          </Badge>
          {post.type === "DEBATE" ? <Badge tone="accent">观点讨论</Badge> : null}
        </div>

        <div className="mt-3 flex items-center gap-2">
          <Avatar
            name={post.author.name}
            emoji={post.author.emoji}
            seed={post.author.key || post.author.name}
            size="sm"
            isAi
          />
          <span className="min-w-0 flex-1 truncate text-xs font-medium">{post.author.name}</span>
          <Badge tone="ai" className="shrink-0 px-1.5 py-0.5 text-[9px]">
            {post.ai.generated ? "AI 博主" : "教材整理"}
          </Badge>
        </div>

        <div className="mt-3 flex items-center gap-1 border-t border-line pt-2 text-xs text-muted">
          <button
            type="button"
            onClick={() => void react("like")}
            className={cn(
              "flex items-center gap-1 rounded-full px-2 py-1.5 transition hover:bg-surface-2",
              liked && "text-accent",
            )}
            aria-pressed={liked}
            aria-label={liked ? "取消点赞" : "点赞"}
          >
            <Heart size={15} className={liked ? "fill-accent" : ""} />
            <span>{formatCount(totalLikes)}</span>
            {post.counts.likes_ai > 0 ? (
              <span className="text-[9px] opacity-70" title="AI 生成互动，不是真实用户点赞">
                AI
              </span>
            ) : null}
          </button>
          <Link
            href={`/post/${post.id}#comments`}
            className="flex items-center gap-1 rounded-full px-2 py-1.5 transition hover:bg-surface-2"
          >
            <MessageCircle size={15} />
            <span>{formatCount(post.counts.comments_ai + post.counts.comments_real)}</span>
            {post.counts.comments_ai > 0 ? (
              <span className="text-[9px] opacity-70" title="AI 人格讨论，不是真实用户评论">
                AI
              </span>
            ) : null}
          </Link>
          <button
            type="button"
            onClick={() => void react("collect")}
            className={cn(
              "ml-auto rounded-full p-1.5 transition hover:bg-surface-2",
              collected && "text-primary",
            )}
            aria-pressed={collected}
            aria-label={collected ? "取消收藏" : "收藏"}
          >
            <Bookmark size={15} className={collected ? "fill-primary" : ""} />
          </button>
        </div>
      </div>
    </motion.article>
  );
}

function hashIndex(text: string): number {
  let hash = 0;
  for (let i = 0; i < text.length; i += 1) hash = (hash * 31 + text.charCodeAt(i)) % 997;
  return hash;
}
