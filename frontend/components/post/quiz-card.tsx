"use client";

import { CheckCircle2, CircleHelp, XCircle } from "lucide-react";
import { useState } from "react";

import { useApp } from "@/components/providers/app-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { KnowledgeNode, QuizResponse } from "@/lib/types";
import { EVIDENCE_LABEL, cn } from "@/lib/utils";

export function QuizCard({
  node,
  postId,
  onMastery,
}: {
  node: KnowledgeNode;
  postId: string;
  onMastery: (nodeId: string, score: number, evidence: string) => void;
}) {
  const { request, showToast } = useApp();
  const [selected, setSelected] = useState<number | null>(null);
  const [result, setResult] = useState<QuizResponse | null>(null);
  const [loading, setLoading] = useState(false);
  if (!node.quiz) return null;

  async function submit() {
    if (selected === null) {
      showToast("先选一个答案", "info");
      return;
    }
    setLoading(true);
    try {
      const data = await request<QuizResponse>("/learning/quiz", {
        method: "POST",
        body: JSON.stringify({ node_id: node.id, answers: [selected], post_id: postId }),
      });
      setResult(data);
      onMastery(node.id, data.mastery.score, data.mastery.evidence_level);
      showToast(data.correct ? "答对了，掌握度 +8" : "已记录，明天会更早复习", data.correct ? "success" : "info");
    } catch (error) {
      showToast(error instanceof Error ? error.message : "提交失败", "error");
    } finally {
      setLoading(false);
    }
  }

  const solved = result?.correct;

  return (
    <div className="rounded-2xl border border-line bg-surface-2/60 p-4">
      <div className="flex items-center gap-2">
        <CircleHelp size={16} className="text-primary" />
        <p className="text-sm font-semibold">知识小测 · {node.name}</p>
        <Badge tone="outline" className="ml-auto">
          {node.difficulty} 星
        </Badge>
      </div>
      <p className="mt-2 text-sm leading-relaxed">{node.quiz.question}</p>

      <div className="mt-3 space-y-2">
        {node.quiz.options.map((option, index) => {
          const isSelected = selected === index;
          const showCorrect = result && index === result.answer_index;
          const showWrong = result && isSelected && !result.correct;
          return (
            <button
              key={index}
              type="button"
              disabled={Boolean(result)}
              onClick={() => setSelected(index)}
              className={cn(
                "flex w-full items-start gap-2 rounded-xl border px-3 py-2.5 text-left text-sm transition",
                isSelected ? "border-primary bg-primary-soft" : "border-line bg-surface hover:border-primary/40",
                showCorrect && "border-success bg-success/10",
                showWrong && "border-danger bg-danger/10",
                result && "cursor-default",
              )}
            >
              <span
                className={cn(
                  "mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px] font-bold",
                  isSelected ? "border-primary bg-primary text-primary-ink" : "border-line text-muted",
                )}
              >
                {String.fromCharCode(65 + index)}
              </span>
              <span>{option}</span>
              {showCorrect ? <CheckCircle2 size={16} className="ml-auto shrink-0 text-success" /> : null}
              {showWrong ? <XCircle size={16} className="ml-auto shrink-0 text-danger" /> : null}
            </button>
          );
        })}
      </div>

      {result ? (
        <div className="mt-3 rounded-xl bg-surface p-3 text-sm">
          <p className={cn("font-semibold", result.correct ? "text-success" : "text-danger")}>
            {result.correct ? "答对了" : `正确答案是 ${String.fromCharCode(65 + result.answer_index)}`}
          </p>
          <p className="mt-1 leading-relaxed text-muted">{result.explanation}</p>
            {!result.correct && result.wrong_reason ? (
              <p className="mt-2 rounded-xl bg-warning/10 px-2 py-1.5 text-[11px] text-warning">
                {result.wrong_reason}
              </p>
            ) : null}
            {!result.correct && result.retry_hint ? (
              <p className="mt-1 rounded-xl bg-surface-2 px-2 py-1.5 text-[11px] text-muted">
                {result.retry_hint}
              </p>
            ) : null}
            {result.support ? (
              <p className="mt-1 rounded-xl bg-primary-soft px-2 py-1.5 text-[11px] text-primary">
                {result.support.reason}
                {result.support.node ? ` 先去补：${result.support.node.name}` : ""}
              </p>
            ) : null}
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted">
            <span>掌握度 {result.mastery.score}</span>
            <span>·</span>
            <span>{EVIDENCE_LABEL[result.mastery.evidence_level] || result.mastery.evidence_level}</span>
          </div>
        </div>
      ) : null}

      <div className="mt-3 flex items-center gap-2">
        <Button size="sm" onClick={() => void submit()} disabled={loading || Boolean(result)}>
          {loading ? "判分中…" : result ? (solved ? "已完成" : "再试一次") : "提交答案"}
        </Button>
        {result && !solved ? (
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setResult(null);
              setSelected(null);
            }}
          >
            重新作答
          </Button>
        ) : null}
        <span className="ml-auto text-[11px] text-muted">测验才算理解证据</span>
      </div>
    </div>
  );
}
