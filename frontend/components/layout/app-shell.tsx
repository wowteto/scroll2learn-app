"use client";

import {
  Bell,
  GraduationCap,
  Home,
  KeyRound,
  Moon,
  Brain,
  Package,
  Settings2,
  ShieldCheck,
  Sun,
  Timer,
  UserRound,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { AuthGate } from "@/components/auth/auth-gate";
import { EmailVerificationBanner } from "@/components/auth/email-verification-banner";
import { LogoMark, Wordmark } from "@/components/brand/logo";
import { useApp } from "@/components/providers/app-provider";
import { useI18n } from "@/lib/i18n";
import { AIStatusBanner } from "@/components/setup/ai-status-banner";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/state";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "首页", en: "Home", icon: Home },
  { href: "/learn", label: "学习", en: "Learn", icon: GraduationCap },
  { href: "/messages", label: "消息", en: "Inbox", icon: Bell },
  { href: "/me", label: "我的", en: "Me", icon: UserRound },
];

const MORE = [
  { href: "/settings/personas", label: "AI 人格", en: "AI personas", icon: Settings2 },
  { href: "/setup", label: "导入 AI Key", en: "AI key", icon: KeyRound },
  { href: "/packs", label: "人格/知识包", en: "Packs", icon: Package },
  { href: "/memory", label: "AI 记忆", en: "AI memory", icon: Brain },
  { href: "/settings", label: "设置", en: "Settings", icon: Settings2 },
  { href: "/admin", label: "管理后台", en: "Admin", icon: ShieldCheck },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname.startsWith(href);
}

export function AppShell({ children }: { children: ReactNode }) {
  const { status, bootError, user, token, theme, setTheme, paceMode, setPaceMode, request, online, retryBoot } = useApp();
  const { t, lang, setLang } = useI18n();
  const pathname = usePathname();
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    const load = async () => {
      try {
        const data = await request<{ unread: number }>("/notifications");
        if (!cancelled) setUnread(data.unread);
      } catch {
        // navigation must keep working when notifications fail
      }
    };
    void load();
    const timer = setInterval(load, 60000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [token, request, pathname]);

  if (status === "loading") {
    return (
      <div className="flex min-h-dvh flex-col items-center justify-center gap-5 px-6 text-center">
        <div className="relative">
          <div className="absolute inset-0 animate-pulse-soft rounded-full bg-primary/20 blur-2xl" />
          <LogoMark size={52} className="relative" />
        </div>
        <div>
          <p className="text-lg font-semibold">正在准备你的 AI 学习社区</p>
          <p className="mt-1 text-sm text-muted">第一次启动会生成公共知识库，请稍等几秒</p>
        </div>
        <div className="flex items-center gap-2 text-sm text-muted">
          <Spinner className="animate-spin" /> 连接后端
        </div>
        <div className="mt-4 grid w-full max-w-sm grid-cols-2 gap-3 opacity-60">
          <div className="skeleton h-32 rounded-2xl" />
          <div className="skeleton mt-6 h-32 rounded-2xl" />
        </div>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center">
        <LogoMark size={44} />
        <p className="text-lg font-semibold">后端还没连上</p>
        <p className="max-w-sm text-sm text-muted">
          {bootError || "请确认 FastAPI 已在 127.0.0.1:8000 启动，然后重试。"}
        </p>
        <div className="flex gap-3">
          <Button onClick={() => void retryBoot()}>重试</Button>
          <Button variant="outline" onClick={() => window.location.reload()}>
            刷新页面
          </Button>
        </div>
        <p className="mt-2 text-xs text-muted">本地启动：backend 里运行 uvicorn app.main:app --port 8000</p>
      </div>
    );
  }

  if (status === "guest" || !user) {
    const legalPath = pathname.startsWith("/privacy") || pathname.startsWith("/terms") || pathname.startsWith("/refund") || pathname.startsWith("/forgot-password") || pathname.startsWith("/setup") || pathname.startsWith("/packs");
    if (legalPath) {
      return (
        <div className="min-h-dvh">
          <main className="mx-auto w-full max-w-3xl px-4 py-10 sm:px-6">{children}</main>
        </div>
      );
    }
    return <AuthGate />;
  }

  const userLabel = user.profile.display_name;

  return (
    <div className="min-h-dvh">
      {!online ? (
        <div className="fixed left-0 right-0 top-0 z-[70] bg-warning px-4 py-2 text-center text-xs font-medium text-black">
          当前离线：内容可能是缓存的，评论和测验会在联网后恢复
        </div>
      ) : null}

      {/* Desktop sidebar */}
      <aside className="fixed left-0 top-0 z-40 hidden h-dvh w-64 flex-col border-r border-line bg-surface/80 px-4 py-5 backdrop-blur-xl lg:flex">
        <Link href="/" className="px-2 py-1" aria-label={t("刷学首页", "Scroll2Learn home")}>
          <Wordmark />
        </Link>
        <p className="mt-1 px-2 text-[11px] text-muted">{t("像刷社交媒体一样，学会任何知识。", "Learn anything, one card at a time.")}</p>

        <nav className="mt-8 space-y-1">
          {NAV.map((item) => {
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "group flex items-center gap-3 rounded-2xl px-3 py-3 text-sm font-medium transition",
                  active ? "bg-primary-soft text-primary" : "text-muted hover:bg-surface-2 hover:text-ink",
                )}
              >
                <item.icon size={20} strokeWidth={active ? 2.4 : 2} />
                <span>{lang === "en" ? item.en : item.label}</span>
                {item.href === "/messages" && unread > 0 ? (
                  <span className="ml-auto rounded-full bg-accent px-1.5 py-0.5 text-[10px] font-bold text-white">
                    {unread > 9 ? "9+" : unread}
                  </span>
                ) : null}
              </Link>
            );
          })}
        </nav>

        <div className="mt-6 border-t border-line pt-4">
          <p className="px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">更多</p>
          <div className="mt-1 space-y-1">
            {MORE.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-2xl px-3 py-2.5 text-sm transition",
                  isActive(pathname, item.href)
                    ? "bg-surface-2 text-ink"
                    : "text-muted hover:bg-surface-2 hover:text-ink",
                )}
              >
                <item.icon size={18} />
                {lang === "en" ? item.en : item.label}
              </Link>
            ))}
          </div>
        </div>

        <div className="mt-auto rounded-2xl bg-surface-2 p-3">
          <div className="flex items-center gap-3">
            <Avatar name={userLabel} seed={user.profile.avatar_seed} size="md" />
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold">{userLabel}</p>
              <p className="truncate text-[11px] text-muted">
                {t("连续 ", "Streak ")}{user.profile.streak_days}{t(" 天", " days")} · {user.profile.level}
              </p>
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1.5">
            <Button
              variant="ghost"
              size="icon"
              aria-label={t("切换主题", "Toggle theme")}
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              aria-label={t("切换语言", "Switch language")}
              onClick={() => setLang(lang === "zh" ? "en" : "zh")}
            >
              {lang === "zh" ? "EN" : "中文"}
            </Button>
            <Button
              variant={paceMode === "slow" ? "primary" : "ghost"}
              size="sm"
              className="flex-1 justify-start"
              onClick={() => setPaceMode(paceMode === "slow" ? "normal" : "slow")}
            >
              <Timer size={14} /> {paceMode === "slow" ? t("慢刷中", "Slow mode on") : t("慢刷模式", "Slow mode")}
            </Button>
          </div>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-40 flex items-center justify-between border-b border-line bg-surface/80 px-4 py-3 backdrop-blur-xl lg:hidden">
        <Link href="/" aria-label={t("刷学首页", "Scroll2Learn home")}>
          <Wordmark compact />
        </Link>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("切换语言", "Switch language")}
            onClick={() => setLang(lang === "zh" ? "en" : "zh")}
          >
            <span className="text-[11px] font-semibold">{lang === "zh" ? "EN" : "中"}</span>
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("切换慢刷模式", "Toggle slow mode")}
            onClick={() => setPaceMode(paceMode === "slow" ? "normal" : "slow")}
          >
            <Timer size={18} className={paceMode === "slow" ? "text-primary" : ""} />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("切换主题", "Toggle theme")}
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </Button>
          <Link href="/me" className="ml-1">
            <Avatar name={userLabel} seed={user.profile.avatar_seed} size="sm" />
          </Link>
        </div>
      </header>

      <main className="safe-bottom lg:pb-10 lg:pl-64">
        <div className="mx-auto w-full max-w-[980px] px-4 py-5 sm:px-6 lg:px-8">
          <AIStatusBanner />
          <EmailVerificationBanner />
          {children}
        </div>
      </main>

      {/* Mobile bottom nav */}
      <nav className="fixed bottom-0 left-0 right-0 z-50 border-t border-line bg-surface/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl lg:hidden">
        <div className="mx-auto grid max-w-md grid-cols-4">
          {NAV.map((item) => {
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "relative flex flex-col items-center gap-1 py-2.5 text-[10px] font-medium transition",
                  active ? "text-primary" : "text-muted",
                )}
              >
                <item.icon size={21} strokeWidth={active ? 2.5 : 2} />
                {lang === "en" ? item.en : item.label}
                {item.href === "/messages" && unread > 0 ? (
                  <span className="absolute right-[26%] top-1.5 h-2 w-2 rounded-full bg-accent ring-2 ring-surface" />
                ) : null}
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
