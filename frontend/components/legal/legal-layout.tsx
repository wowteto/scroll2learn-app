import Link from "next/link";
import type { ReactNode } from "react";

import { LogoMark } from "@/components/brand/logo";

export function LegalLayout({
  title,
  updated,
  children,
}: {
  title: string;
  updated: string;
  children: ReactNode;
}) {
  return (
    <article className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2 text-sm text-muted hover:text-ink">
          <LogoMark size={24} /> 回刷学
        </Link>
        <span className="text-[11px] text-muted">更新：{updated}</span>
      </div>
      <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
      <div className="prose-study mt-5 space-y-4 rounded-card border border-line bg-surface p-5 text-sm leading-relaxed shadow-soft sm:p-7">
        {children}
      </div>
      <div className="mt-5 flex flex-wrap gap-3 text-xs text-muted">
        <Link href="/privacy" className="hover:text-ink">隐私通知</Link>
        <Link href="/terms" className="hover:text-ink">服务条款</Link>
        <Link href="/refund" className="hover:text-ink">退款条款</Link>
      </div>
      <p className="mt-4 text-[10px] leading-relaxed text-muted">
        本页是 MVP 内测说明模板，不构成正式法律意见；正式商业上线前需由专业人士审核并补充运营主体与联系方式。
      </p>
    </article>
  );
}
