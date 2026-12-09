"use client";

import { Bot, CornerDownRight, MessagesSquare, RefreshCw, Send, Sparkles, Wand2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { useApp } from "@/components/providers/app-provider";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/state";
import type { AIAuthor, CommentData, Counts, PersonaItem } from "@/lib/types";
import { cn, timeAgo } from "@/lib/utils";

interface CommentsProps {
  postId: string;
  host?: AIAuthor | null;
  mentionRequest?: number;
  onCounts?: (counts: Counts) => void;
}

interface CommentsPayload {
  comments: CommentData[];
  total: number;
  counts: Counts;
}

export function Comments({ postId, host, mentionRequest = 0, onCounts }: CommentsProps) {
  const { request, showToast } = useApp();
  const [comments, setComments] = useState<CommentData[]>([]);
  const [total, setTotal] = useState(0);
  const [counts, setCounts] = useState<Counts | null>(null);
  const [personas, setPersonas] = useState<PersonaItem[]>([]);
  const [body, setBody] = useState("");
  const [parentId, setParentId] = useState<string | null>(null);
  const [replyName, setReplyName] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [dialogueLoading, setDialogueLoading] = useState(false);
  const [error, setError] = useState("");
  const textarea = useRef<HTMLTextAreaElement | null>(null);

  const chipPersonas = host
    ? [host, ...personas.filter((persona) => persona.key !== host.key && persona.id !== host.id)]
    : personas;

  const applyCounts = (next: Counts) => {
    setCounts(next);
    onCounts?.(next);
  };

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await request<CommentsPayload>(`/posts/${postId}/comments`);
      setComments(data.comments);
      setTotal(data.total);
      applyCounts(data.counts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "评论加载失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    request<{ personas: PersonaItem[] }>("/personas")
      .then((data) => setPersonas(data.personas))
      .catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [postId]);

  function focusReply(targetId: string, name: string) {
    setParentId(targetId);
    setReplyName(name);
    textarea.current?.focus();
    textarea.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function addMention(name: string) {
    setBody((prev) => `${prev}${prev.endsWith(" ") || prev === "" ? "" : " "}@${name} `);
    textarea.current?.focus();
  }

  useEffect(() => {
    if (mentionRequest <= 0 || !host) return;
    setBody((prev) => (prev.includes(`@${host.name}`) ? prev : `${prev}${prev === "" ? "" : " "}@${host.name} `));
    textarea.current?.focus();
  }, [mentionRequest, host]);

  async function aiDialogue() {
    setDialogueLoading(true);
    try {
      const data = await request<{ comment: CommentData }>(`/posts/${postId}/ai-dialogue`, { method: "POST" });
      setComments((prev) => [data.comment, ...prev]);
      const added = 1 + data.comment.replies.length;
      setTotal((prev) => prev + added);
      if (counts) applyCounts({ ...counts, comments_ai: counts.comments_ai + added });
      showToast("AI 人格们聊了起来", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "AI 对话失败", "error");
    } finally {
      setDialogueLoading(false);
    }
  }

  async function submit() {
    const text = body.trim();
    if (!text) {
      showToast("先写一句你的想法或问题", "info");
      return;
    }
    setSending(true);
    try {
      const data = await request<{ comment: CommentData; ai_replies: CommentData[]; ai_mode: string }>(
        `/posts/${postId}/comments`,
        { method: "POST", body: JSON.stringify({ body: text, parent_id: parentId }) },
      );
      const created: CommentData = { ...data.comment, replies: data.ai_replies };
      if (parentId) {
        setComments((prev) => attachReply(prev, parentId, created));
      } else {
        setComments((prev) => [created, ...prev]);
      }
      setTotal((prev) => prev + 1 + data.ai_replies.length);
      if (counts) {
        applyCounts({
          ...counts,
          comments_real: counts.comments_real + 1,
          comments_ai: counts.comments_ai + data.ai_replies.length,
        });
      }
      setBody("");
      setParentId(null);
      setReplyName("");
      showToast(`已发出，${data.ai_replies.length} 个 AI 人格加入了讨论`, "success");
      setTimeout(() => {
        document.getElementById(`comment-${created.id}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 120);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "发送失败", "error");
    } finally {
      setSending(false);
    }
  }

  async function summarize() {
    setSummarizing(true);
    try {
      const data = await request<{ comment: CommentData }>(`/posts/${postId}/comments/summary`, {
        method: "POST",
      });
      const summary = { ...data.comment, replies: [] };
      setComments((prev) => [summary, ...prev]);
      setTotal((prev) => prev + 1);
      if (counts) applyCounts({ ...counts, comments_ai: counts.comments_ai + 1 });
      showToast("AI 已总结这场讨论", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "总结失败", "error");
    } finally {
      setSummarizing(false);
    }
  }

  return (
    <section id="comments" className="mt-8 scroll-mt-24">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-bold">讨论</h2>
        {counts ? (
          <span className="text-xs text-muted">
            AI 讨论 {counts.comments_ai} · 真实用户 {counts.comments_real}
          </span>
        ) : null}
        <Button
          variant="outline"
          size="sm"
          className="ml-auto"
          disabled={dialogueLoading}
          onClick={() => void aiDialogue()}
        >
          {dialogueLoading ? <RefreshCw size={14} className="animate-spin" /> : <MessagesSquare size={14} />}
          AI 互相聊
        </Button>
        <Button
          variant="outline"
          size="sm"
          disabled={summarizing || total < 2}
          onClick={() => void summarize()}
        >
          {summarizing ? <RefreshCw size={14} className="animate-spin" /> : <Wand2 size={14} />}
          AI 总结讨论
        </Button>
      </div>

      <div className="mt-3 rounded-card border border-line bg-surface p-3 shadow-soft">
        {parentId ? (
          <div className="mb-2 flex items-center gap-2 rounded-xl bg-primary-soft px-3 py-2 text-xs text-primary">
            <CornerDownRight size={13} />
            正在回复 {replyName}
            <button
              type="button"
              className="ml-auto font-medium underline-offset-2 hover:underline"
              onClick={() => {
                setParentId(null);
                setReplyName("");
              }}
            >
              取消
            </button>
          </div>
        ) : null}
        <textarea
          ref={textarea}
          value={body}
          onChange={(event) => setBody(event.target.value)}
          rows={3}
          maxLength={1000}
          placeholder="说点你自己的理解，或 @学霸 追问…（AI 会以不同人格参与讨论）"
          className="w-full resize-none rounded-xl border border-line bg-surface-2/50 p-3 text-sm outline-none transition placeholder:text-muted/70 focus:border-primary"
        />
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          {chipPersonas.map((persona) => (
            <button
              key={persona.key || persona.id}
              type="button"
              onClick={() => addMention(persona.name)}
              className="rounded-full border border-line bg-surface px-2 py-1 text-[11px] text-muted transition hover:border-primary/40 hover:text-ink"
            >
              {persona.emoji} @{persona.name}
              {host && (persona.key === host.key || persona.id === host.id) ? (
                <span className="ml-1 text-[9px] text-primary">本帖 AI 博主</span>
              ) : null}
            </button>
          ))}
          <span className="ml-auto text-[10px] text-muted">AI 人格均标注 · 不伪装真人</span>
          <Button size="sm" disabled={sending} onClick={() => void submit()}>
            {sending ? <RefreshCw size={14} className="animate-spin" /> : <Send size={14} />}
            {sending ? "AI 思考中" : "发送"}
          </Button>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {loading ? (
          <div className="space-y-3">
            {[0, 1].map((index) => (
              <div key={index} className="rounded-2xl border border-line bg-surface p-4">
                <div className="skeleton h-4 w-28" />
                <div className="mt-2 skeleton h-3 w-full" />
                <div className="mt-1 skeleton h-3 w-2/3" />
              </div>
            ))}
          </div>
        ) : error ? (
          <EmptyState title="评论没加载出来" description={error} action={{ label: "重试", onClick: () => void load() }} />
        ) : comments.length === 0 ? (
          <EmptyState
            title="还没有人讨论"
            description="发第一条评论，AI 人格会来回应你。"
          />
        ) : (
          comments.map((comment) => (
            <CommentNode
              key={comment.id}
              comment={comment}
              onReply={(id, name) => focusReply(id, name)}
            />
          ))
        )}
      </div>
    </section>
  );
}

function CommentNode({
  comment,
  onReply,
  depth = 0,
}: {
  comment: CommentData;
  onReply: (id: string, name: string) => void;
  depth?: number;
}) {
  return (
    <div id={`comment-${comment.id}`} className={cn(depth > 0 && "ml-3 border-l border-line pl-3 sm:ml-5 sm:pl-4")}>
      <div className="rounded-2xl border border-line bg-surface p-3.5 shadow-soft">
        <div className="flex items-center gap-2">
          <Avatar
            name={comment.persona?.name || comment.author.display_name}
            emoji={comment.persona?.emoji}
            seed={comment.persona?.key || comment.author.display_name}
            size="sm"
            isAi={comment.is_ai}
          />
          <span className="text-sm font-semibold">{comment.persona?.name || comment.author.display_name}</span>
          {comment.is_ai ? (
            <>
              <Badge tone="ai" className="px-1.5 py-0.5 text-[9px]">
                AI 人格
              </Badge>
              <Badge tone="outline" className="px-1.5 py-0.5 text-[9px]">
                长期角色
              </Badge>
              {comment.persona?.style ? <span className="text-[10px] text-muted">{comment.persona.style}</span> : null}
            </>
          ) : (
            <Badge tone="outline" className="px-1.5 py-0.5 text-[9px]">
              用户
            </Badge>
          )}
          <span className="ml-auto text-[10px] text-muted">{timeAgo(comment.created_at)}</span>
        </div>
        <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed">{comment.body}</p>
        <div className="mt-2 flex items-center gap-2">
          <button
            type="button"
            onClick={() => onReply(comment.id, comment.persona?.name || comment.author.display_name)}
            className="text-[11px] text-muted transition hover:text-primary"
          >
            回复
          </button>
          {comment.is_ai ? (
            <span className="flex items-center gap-1 text-[10px] text-muted">
              <Bot size={11} />
              {comment.provider === "seed-curated"
                ? "公共知识库"
                : comment.provider === "offline-engine"
                  ? "离线引擎"
                  : comment.provider}{" "}
              生成
            </span>
          ) : null}
        </div>
      </div>

      {comment.replies.length > 0 ? (
        <div className="mt-2 space-y-2">
          {comment.replies.map((reply) => (
            <CommentNode key={reply.id} comment={reply} onReply={onReply} depth={depth + 1} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function attachReply(comments: CommentData[], parentId: string, reply: CommentData): CommentData[] {
  return comments.map((comment) => {
    if (comment.id === parentId) {
      return { ...comment, replies: [...comment.replies, reply] };
    }
    if (comment.replies.length > 0) {
      return { ...comment, replies: attachReply(comment.replies, parentId, reply) };
    }
    return comment;
  });
}
