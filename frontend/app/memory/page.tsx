"use client";

import { Brain, RefreshCw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useApp } from "@/components/providers/app-provider";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n";

type Event = {
  id: string;
  kind: string;
  summary: string;
  weight: number;
  source: string;
  created_at: string;
  topic: string;
};

type Model = {
  summary: string;
  traits: { preferred?: string[]; topics?: string[]; event_count?: number };
  event_count: number;
  version: number;
};

export default function MemoryPage() {
  const { t } = useI18n();
  const { request } = useApp();
  const [model, setModel] = useState<Model | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const data = await request<{ model: Model; events: Event[] }>("/memory");
      setModel(data.model);
      setEvents(data.events);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("读取失败", "Could not load"));
    }
  }, [request, t]);

  useEffect(() => {
    void load();
  }, [load]);

  async function remove(id: string) {
    setBusy(`del:${id}`);
    setError("");
    try {
      const data = await request<{ model: Model }>(`/memory/${id}`, { method: "DELETE" });
      setModel(data.model);
      setEvents((prev) => prev.filter((item) => item.id !== id));
      setNotice(t("已删除这条记忆", "Memory deleted"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("删除失败", "Delete failed"));
    } finally {
      setBusy("");
    }
  }

  async function forgetAll() {
    setBusy("forget");
    setError("");
    try {
      const data = await request<{ removed: number; model: Model }>("/memory/forget", { method: "POST" });
      setModel(data.model);
      setEvents([]);
      setNotice(`${t("已清除 ", "Removed ")}${data.removed}${t(" 条记忆", " memories")}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("清除失败", "Failed"));
    } finally {
      setBusy("");
    }
  }

  async function consolidate() {
    setBusy("consolidate");
    setError("");
    try {
      const data = await request<{ model: Model }>("/memory/consolidate", { method: "POST" });
      setModel(data.model);
      await load();
      setNotice(t("已重新整理记忆（旧记忆权重会衰减）", "Memory consolidated (older items decay)"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("整理失败", "Failed"));
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-5 flex items-start gap-3">
        <Brain size={26} className="mt-1 text-primary" />
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t("AI 记得你什么", "What the AI remembers")}</h1>
          <p className="mt-1 text-sm text-muted">
            {t(
              "这些记忆只属于你，按 user_id 隔离。AI 回复前会按语义检索旧记忆；你可以随时删除或全部忘掉。",
              "These memories belong to you and are isolated per user. Replies retrieve them by relevance; you can delete one or forget everything.",
            )}
          </p>
        </div>
      </div>

      <div className="rounded-card border border-line bg-surface p-4 shadow-soft">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold">{t("AI 对你的长期印象", "Long-term impression")}</span>
          <span className="rounded-full bg-surface-2 px-2 py-0.5 text-[10px] text-muted">
            {model ? `${model.event_count} ${t("条记忆", "events")}` : "…"}
          </span>
          <Button size="sm" variant="outline" className="ml-auto" disabled={busy !== ""} onClick={() => void consolidate()}>
            <RefreshCw size={13} /> {t("整理记忆", "Consolidate")}
          </Button>
          <Button size="sm" variant="ghost" disabled={busy !== "" || events.length === 0} onClick={() => void forgetAll()}>
            <Trash2 size={13} /> {t("全部忘掉", "Forget all")}
          </Button>
        </div>
        <p className="mt-3 text-sm leading-relaxed">{model?.summary || t("还没有长期印象。多聊几次、做几次测验就会长出来。", "No impression yet. A few conversations and quizzes will build it.")}</p>
        {model?.traits?.preferred?.length ? (
          <div className="mt-2 flex flex-wrap gap-1">
            {model.traits.preferred.map((trait) => (
              <span key={trait} className="rounded-full bg-primary-soft px-2 py-0.5 text-[10px] text-primary">
                {trait}
              </span>
            ))}
          </div>
        ) : null}
      </div>

      {error ? <p className="mt-3 rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p> : null}
      {notice ? <p className="mt-3 rounded-xl bg-success/10 px-3 py-2 text-xs text-success">{notice}</p> : null}

      <div className="mt-5 space-y-2">
        {events.length ? (
          events.map((event) => (
            <div key={event.id} className="rounded-2xl border border-line bg-surface p-3">
              <div className="flex flex-wrap items-center gap-2 text-[10px] text-muted">
                <span className="rounded-full bg-surface-2 px-2 py-0.5">{event.kind}</span>
                <span>{event.created_at.slice(0, 10)}</span>
                <span>{t("权重", "weight")} {event.weight}</span>
                {event.source ? <span>{event.source}</span> : null}
                <Button
                  size="sm"
                  variant="ghost"
                  className="ml-auto"
                  disabled={busy !== ""}
                  onClick={() => void remove(event.id)}
                >
                  <Trash2 size={12} /> {t("删除", "Delete")}
                </Button>
              </div>
              <p className="mt-2 text-sm leading-relaxed">{event.summary}</p>
            </div>
          ))
        ) : (
          <div className="rounded-2xl border border-dashed border-line bg-surface p-4 text-xs text-muted">
            {t("还没有记忆条目。去评论区 @ 一个人格聊几句。", "No memory entries yet. Mention a persona in a comment to start.")}
          </div>
        )}
      </div>

      <div className="mt-5 flex gap-2">
        <Button asChild variant="ghost" className="h-10">
          <Link href="/">{t("回首页", "Home")}</Link>
        </Button>
        <Button asChild variant="ghost" className="h-10">
          <Link href="/setup">{t("AI Provider", "AI providers")}</Link>
        </Button>
      </div>
    </div>
  );
}
