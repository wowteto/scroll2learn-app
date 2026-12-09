"use client";

import { Bell, CheckCheck, ChevronRight, MessageSquare, RefreshCw, CalendarClock, Sparkles } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { useApp } from "@/components/providers/app-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState } from "@/components/ui/state";
import type { NotificationItem } from "@/lib/types";
import { cn, timeAgo } from "@/lib/utils";

const TYPE_META: Record<string, { label: string; icon: typeof Bell; tone: "primary" | "accent" | "neutral" }> = {
  ai_reply: { label: "AI 回复", icon: MessageSquare, tone: "primary" },
  review: { label: "复习提醒", icon: CalendarClock, tone: "accent" },
  ai_invite: { label: "讨论邀请", icon: Sparkles, tone: "neutral" },
};

export default function MessagesPage() {
  const { request, showToast } = useApp();
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await request<{ items: NotificationItem[]; unread: number }>("/notifications");
      setItems(data.items);
      setUnread(data.unread);
    } catch (err) {
      setError(err instanceof Error ? err.message : "消息加载失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function markRead(id: string) {
    try {
      await request(`/notifications/${id}/read`, { method: "POST" });
      setItems((prev) => prev.map((item) => (item.id === id ? { ...item, read: true } : item)));
      setUnread((prev) => Math.max(0, prev - 1));
    } catch (err) {
      showToast(err instanceof Error ? err.message : "操作失败", "error");
    }
  }

  async function markAll() {
    try {
      await request("/notifications/read-all", { method: "POST" });
      setItems((prev) => prev.map((item) => ({ ...item, read: true })));
      setUnread(0);
      showToast("都标成已读了", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "操作失败", "error");
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <header className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">Inbox</p>
          <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight sm:text-3xl">
            消息
            {unread > 0 ? <Badge tone="accent">{unread} 未读</Badge> : null}
          </h1>
          <p className="mt-1 text-sm text-muted">只有真实有用的提醒：AI 回复、复习到期、讨论邀请。</p>
        </div>
        <div className="flex gap-1">
          <Button variant="ghost" size="icon" aria-label="刷新" onClick={() => void load()}>
            <RefreshCw size={17} className={loading ? "animate-spin" : ""} />
          </Button>
          {items.some((item) => !item.read) ? (
            <Button variant="outline" size="sm" onClick={() => void markAll()}>
              <CheckCheck size={14} /> 全部已读
            </Button>
          ) : null}
        </div>
      </header>

      <div className="mt-5 space-y-2">
        {loading ? (
          [0, 1, 2].map((index) => (
            <div key={index} className="rounded-2xl border border-line bg-surface p-4">
              <div className="skeleton h-4 w-32" />
              <div className="mt-2 skeleton h-3 w-full" />
            </div>
          ))
        ) : error ? (
          <ErrorState message={error} onRetry={() => void load()} />
        ) : items.length === 0 ? (
          <EmptyState
            title="还没有消息"
            description="去发一条评论，或设定一个学习目标，AI 回复和复习提醒会出现在这里。"
            action={{ label: "去首页刷一篇", onClick: () => (window.location.href = "/") }}
          />
        ) : (
          items.map((item) => {
            const meta = TYPE_META[item.type] || { label: "提醒", icon: Bell, tone: "neutral" as const };
            const Icon = meta.icon;
            return (
              <div
                key={item.id}
                className={cn(
                  "flex items-start gap-3 rounded-2xl border p-4 shadow-soft transition",
                  item.read ? "border-line bg-surface/70" : "border-primary/25 bg-surface",
                )}
              >
                <div
                  className={cn(
                    "flex h-9 w-9 shrink-0 items-center justify-center rounded-xl",
                    item.read ? "bg-surface-2 text-muted" : "bg-primary-soft text-primary",
                  )}
                >
                  <Icon size={17} />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold">{item.title}</p>
                    <Badge tone={meta.tone} className="text-[9px]">
                      {meta.label}
                    </Badge>
                    {!item.read ? <span className="h-1.5 w-1.5 rounded-full bg-accent" /> : null}
                    <span className="ml-auto text-[10px] text-muted">{timeAgo(item.created_at)}</span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-muted">{item.body}</p>
                  <div className="mt-2 flex items-center gap-3">
                    {item.link ? (
                      <Link
                        href={item.link}
                        onClick={() => void markRead(item.id)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-primary"
                      >
                        去看看 <ChevronRight size={11} />
                      </Link>
                    ) : null}
                    {!item.read ? (
                      <button
                        type="button"
                        onClick={() => void markRead(item.id)}
                        className="text-[11px] text-muted hover:text-ink"
                      >
                        标为已读
                      </button>
                    ) : null}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      <p className="mt-6 text-center text-[11px] text-muted">
        不为了活跃度发通知；没有内容时这里就会安静。
      </p>
    </div>
  );
}
