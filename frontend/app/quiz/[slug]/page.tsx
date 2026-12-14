"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { useApp } from "@/components/providers/app-provider";
import { cn } from "@/lib/utils";

type Tier = { question: string; options: string[]; answer: number; explanation: string; level?: number };
type NodeDetail = {
  node: { id: string; slug: string; name: string; domain: string; summary: string; quiz: Tier & { tiers?: Tier[] } };
  mastery: { score: number; evidence_level: string; next_review_at: string | null };
  prerequisite: { slug: string; name: string } | null;
  post_id: string | null;
};
type Result = {
  correct: boolean;
  answer_index: number;
  explanation: string;
  level: number;
  tier_count: number;
  next_level: number | null;
  wrong_reason?: string;
  retry_hint?: string;
  support?: { node: { slug: string; name: string } | null; reason: string } | null;
  mastery: { score: number };
};

export default function QuizPage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const { request } = useApp();
  const [data, setData] = useState<NodeDetail | null>(null);
  const [level, setLevel] = useState(1);
  const [selected, setSelected] = useState<number | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    request<NodeDetail>(`/learning/node/${params.slug}`)
      .then((d) => { if (!cancelled) setData(d); })
      .catch((err) => { if (!cancelled) setError(err instanceof Error ? err.message : "加载失败"); });
    return () => { cancelled = true; };
  }, [params.slug, request]);

  const tiers: Tier[] = data?.node.quiz?.tiers?.length
    ? data.node.quiz.tiers
    : data?.node.quiz?.question
      ? [data.node.quiz]
      : [];
  const tier = tiers[level - 1];

  async function submit() {
    if (!data || selected === null) return;
    setBusy(true);
    setError("");
    try {
      const res = await request<Result>("/learning/quiz", {
        method: "POST",
        body: JSON.stringify({ node_id: data.node.id, answers: [selected], level, post_id: data.post_id }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "提交失败");
    } finally {
      setBusy(false);
    }
  }

  if (error && !data) return <div className="mx-auto max-w-xl p-6 text-sm text-danger">{error}</div>;
  if (!data) return <div className="mx-auto max-w-xl p-6 text-sm text-muted">加载中…</div>;
  if (!tier) return (
    <div className="mx-auto max-w-xl p-6">
      <p className="text-sm text-muted">这个知识点还没有测验。</p>
      <Button className="mt-3" onClick={() => router.push("/learn")}>回学习页</Button>
    </div>
  );

  return (
    <div className="mx-auto max-w-xl">
      <div className="mb-4 flex items-center gap-2 text-[11px] text-muted">
        <Link href="/learn" className="hover:text-ink">学习</Link>
        <span>/</span>
        <span>{data.node.domain}</span>
      </div>
      <h1 className="text-xl font-bold tracking-tight">{data.node.name}</h1>
      <p className="mt-1 text-xs text-muted">
        掌握度 {data.mastery.score}/70 · 第 {level}/{tiers.length} 档
      </p>

      <div className="mt-4 rounded-card border border-line bg-surface p-4 shadow-soft">
        <p className="text-sm font-semibold">{tier.question}</p>
        <div className="mt-3 space-y-2">
          {tier.options.map((option, index) => (
            <button
              key={index}
              type="button"
              disabled={Boolean(result)}
              onClick={() => setSelected(index)}
              className={cn(
                "flex w-full items-center gap-2 rounded-xl border px-3 py-2 text-left text-sm transition",
                selected === index ? "border-primary bg-primary-soft/40" : "border-line hover:border-primary/40",
                result && index === result.answer_index && "border-success bg-success/10",
                result && selected === index && !result.correct && "border-danger bg-danger/10",
              )}
            >
              <span className="text-xs font-semibold text-muted">{String.fromCharCode(65 + index)}</span>
              <span>{option}</span>
            </button>
          ))}
        </div>

        {!result ? (
          <Button className="mt-4 h-11 w-full" disabled={selected === null || busy} onClick={() => void submit()}>
            {busy ? "判分中…" : "提交答案"}
          </Button>
        ) : (
          <div className="mt-3 space-y-2">
            <p className={cn("text-sm font-semibold", result.correct ? "text-success" : "text-danger")}>
              {result.correct ? "答对了" : `正确答案是 ${String.fromCharCode(65 + result.answer_index)}`}
            </p>
            <p className="text-xs leading-relaxed text-muted">{result.explanation}</p>
            {result.wrong_reason ? <p className="rounded-xl bg-warning/10 px-2 py-1.5 text-[11px] text-warning">{result.wrong_reason}</p> : null}
            {result.retry_hint ? <p className="rounded-xl bg-surface-2 px-2 py-1.5 text-[11px] text-muted">{result.retry_hint}</p> : null}
            {result.support?.node ? (
              <p className="rounded-xl bg-primary-soft px-2 py-1.5 text-[11px] text-primary">
                {result.support.reason} 先去补：{result.support.node.name}
              </p>
            ) : null}
            <div className="flex flex-wrap gap-2 pt-1">
              {result.next_level ? (
                <Button size="sm" onClick={() => { setLevel(result.next_level!); setResult(null); setSelected(null); }}>
                  挑战第 {result.next_level} 档
                </Button>
              ) : null}
              <Button size="sm" variant="outline" onClick={() => { setResult(null); setSelected(null); }}>再试一次</Button>
              {result.support?.node ? (
                <Button size="sm" variant="ghost" onClick={() => router.push(`/quiz/${result.support!.node!.slug}`)}>
                  去补前置
                </Button>
              ) : null}
              {data.post_id ? (
                <Button size="sm" variant="ghost" onClick={() => router.push(`/post/${data.post_id}`)}>看这张卡</Button>
              ) : null}
            </div>
          </div>
        )}
        {error ? <p className="mt-2 text-xs text-danger">{error}</p> : null}
      </div>
    </div>
  );
}
