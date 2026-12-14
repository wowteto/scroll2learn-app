"use client";

import Link from "next/link";
import { ArrowRight, Brain, KeyRound, Package, ShieldCheck, UserRound } from "lucide-react";

import { LogoMark } from "@/components/brand/logo";
import { useI18n } from "@/lib/i18n";

const ITEMS = [
  { href: "/setup", icon: KeyRound, zh: "AI Provider 与 API Key", en: "AI provider & API keys", noteZh: "接任意厂商：填 URL + Key，自动拉模型", noteEn: "Any vendor: URL + key, auto-fetch models" },
  { href: "/packs", icon: Package, zh: "人格包 / 知识包", en: "Persona & topic packs", noteZh: "导出、导入、官方包一键用", noteEn: "Export, import, official packs" },
  { href: "/memory", icon: Brain, zh: "AI 记忆", en: "AI memory", noteZh: "查看 AI 记得你什么，可删除", noteEn: "See what the AI remembers; delete" },
  { href: "/me", icon: UserRound, zh: "账户与偏好", en: "Account & preferences", noteZh: "绑定邮箱、主题、字号、慢刷", noteEn: "Email, theme, text size, pace" },
  { href: "/admin", icon: ShieldCheck, zh: "管理后台", en: "Admin", noteZh: "成本、失败率、内容报告", noteEn: "Cost, failures, reports" },
];

export default function SettingsPage() {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-5 flex items-center gap-3">
        <LogoMark size={30} />
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t("设置", "Settings")}</h1>
          <p className="mt-1 text-sm text-muted">
            {t("登录后也能在这里管理 API Key、记忆、账户与后台。", "After signing in you can manage keys, memory, account and admin here.")}
          </p>
        </div>
      </div>

      <div className="grid gap-2">
        {ITEMS.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="flex items-center gap-3 rounded-2xl border border-line bg-surface p-3 shadow-soft transition hover:border-primary/40"
          >
            <span className="rounded-xl bg-primary-soft p-2 text-primary">
              <item.icon size={16} />
            </span>
            <span className="min-w-0">
              <span className="block text-sm font-semibold">{t(item.zh, item.en)}</span>
              <span className="block text-[11px] text-muted">{t(item.noteZh, item.noteEn)}</span>
            </span>
            <ArrowRight size={14} className="ml-auto text-muted" />
          </Link>
        ))}
      </div>
    </div>
  );
}
