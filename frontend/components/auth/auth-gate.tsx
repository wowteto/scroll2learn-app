"use client";

import { ArrowRight, LockKeyhole, Mail, ShieldCheck, UserRound } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { LogoMark, Wordmark } from "@/components/brand/logo";
import { useApp } from "@/components/providers/app-provider";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n";

type Tab = "login" | "register" | "local";

export function AuthGate() {
  const { login, register, anonymousLogin, localLogin, localRegister, showToast } = useApp();
  const { t, lang, setLang } = useI18n();
  const [tab, setTab] = useState<Tab>("login");
  const [localMode, setLocalMode] = useState<"login" | "register">("login");
  const [handle, setHandle] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [privacy, setPrivacy] = useState(false);
  const [terms, setTerms] = useState(false);
  const [refund, setRefund] = useState(false);
  const [loading, setLoading] = useState(false);
  const [anonymousLoading, setAnonymousLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit() {
    setError("");
    if (tab === "local") {
      if (!/^[a-z0-9_]{3,20}$/.test(handle.trim().toLowerCase())) {
        setError(t("用户名只能是 3-20 位小写字母、数字或下划线", "Handle must be 3-20 lowercase letters, digits or _"));
        return;
      }
      if (!password) {
        setError(t("请填写密码", "Enter your password"));
        return;
      }
      if (localMode === "register") {
        if (password.length < 8) {
          setError(t("密码至少 8 位", "Password must be at least 8 characters"));
          return;
        }
        if (password !== confirm) {
          setError(t("两次密码不一致", "Passwords do not match"));
          return;
        }
        if (!displayName.trim()) {
          setError(t("给自己起一个显示名称", "Pick a display name"));
          return;
        }
        if (!privacy || !terms || !refund) {
          setError(t("请勾选隐私通知、服务条款和退款条款", "Accept privacy, terms and refund policies"));
          return;
        }
      }
      setLoading(true);
      try {
        if (localMode === "login") {
          await localLogin(handle.trim().toLowerCase(), password);
          showToast(t("本机账户登录成功", "Local account signed in"), "success");
        } else {
          await localRegister({
            handle: handle.trim().toLowerCase(),
            password,
            display_name: displayName.trim(),
            accept_privacy: privacy,
            accept_terms: terms,
            accept_refund: refund,
          });
          showToast(t("本机账户已创建", "Local account created"), "success");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : t("操作失败", "Something went wrong"));
      } finally {
        setLoading(false);
      }
      return;
    }
    if (!email.trim() || !password) {
      setError(t("请填写邮箱和密码", "Enter your email and password"));
      return;
    }
    if (tab === "register") {
      if (password.length < 8) {
        setError(t("密码至少 8 位", "Password must be at least 8 characters"));
        return;
      }
      if (password !== confirm) {
        setError(t("两次密码不一致", "Passwords do not match"));
        return;
      }
      if (!displayName.trim()) {
        setError(t("给自己起一个显示名称", "Pick a display name"));
        return;
      }
      if (!privacy || !terms || !refund) {
        setError(t("请勾选隐私通知、服务条款和退款条款", "Accept privacy, terms and refund policies"));
        return;
      }
    }
    setLoading(true);
    try {
      if (tab === "login") {
        await login(email.trim(), password);
        showToast(t("登录成功", "Signed in"), "success");
      } else {
        await register({
          email: email.trim(),
          password,
          display_name: displayName.trim(),
          accept_privacy: privacy,
          accept_terms: terms,
          accept_refund: refund,
        });
        showToast(t("注册成功，欢迎来到刷学", "Account created, welcome"), "success");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t("操作失败", "Something went wrong"));
    } finally {
      setLoading(false);
    }
  }

  async function tryAnonymous() {
    setAnonymousLoading(true);
    setError("");
    try {
      await anonymousLogin();
      showToast(t("已进入匿名体验", "Entering as guest"), "success");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("匿名登录失败", "Guest sign-in failed"));
    } finally {
      setAnonymousLoading(false);
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center bg-bg px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex justify-center">
            <LogoMark size={48} />
          </div>
          <div className="flex justify-center gap-1 text-[11px]">
            <button
              type="button"
              onClick={() => setLang("zh")}
              className={lang === "zh" ? "font-semibold text-ink" : "text-muted"}
            >
              中文
            </button>
            <span className="text-muted">/</span>
            <button
              type="button"
              onClick={() => setLang("en")}
              className={lang === "en" ? "font-semibold text-ink" : "text-muted"}
            >
              English
            </button>
          </div>
          <h1 className="mt-2 text-2xl font-bold tracking-tight">{t("刷学 Scroll2Learn", "Scroll2Learn")}</h1>
          <p className="mt-1 text-sm text-muted">{t("像刷社交媒体一样，学会任何知识。", "Learn anything, one card at a time.")}</p>
        </div>

        <div className="rounded-3xl border border-line bg-surface p-5 shadow-lift sm:p-6">
          <div className="grid grid-cols-3 rounded-full bg-surface-2 p-1">
            {([
              ["login", t("登录", "Log in")],
              ["register", t("注册", "Sign up")],
              ["local", t("本机", "Local")],
            ] as Array<[Tab, string]>).map(([item, label]) => (
              <button
                key={item}
                type="button"
                onClick={() => {
                  setTab(item);
                  setError("");
                }}
                className={`rounded-full py-2 text-sm font-medium transition ${
                  tab === item ? "bg-surface text-ink shadow-soft" : "text-muted"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "local" ? (
            <p className="mt-3 rounded-xl bg-surface-2/60 px-3 py-2 text-[11px] leading-relaxed text-muted">
              {t("本机账户不需要邮箱，只在这台电脑上有效。", "A local account needs no email and only works on this computer.")}
              {t("想在别的设备登录、或要收验证码/找回密码，请用「注册」。", "To use another device or receive codes, use Sign up instead.")}
              {localMode === "register" ? null : (
                <button
                  type="button"
                  className="ml-1 text-primary underline-offset-2 hover:underline"
                  onClick={() => {
                    setLocalMode("register");
                    setError("");
                  }}
                >
                  {t("第一次用？创建本机账户", "First time? Create a local account")}
                </button>
              )}
            </p>
          ) : null}

          {tab === "local" ? (
            <label className="mt-3 block text-xs font-semibold">
              {t("用户名", "Username")}
              <div className="relative mt-1">
                <UserRound size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                <input
                  value={handle}
                  onChange={(event) => setHandle(event.target.value.toLowerCase())}
                  autoComplete="username"
                  placeholder={t("例如 xiao_shua", "e.g. xiao_shua")}
                  className="h-11 w-full rounded-xl border border-line bg-surface-2/50 pl-9 pr-3 text-sm outline-none focus:border-primary"
                />
              </div>
            </label>
          ) : null}

          <div className="mt-5 space-y-3">
            {tab === "register" || (tab === "local" && localMode === "register") ? (
              <label className="block text-xs font-semibold">
                {t("显示名称", "Display name")}
                <div className="relative mt-1">
                  <UserRound size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                  <input
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                    maxLength={40}
                    placeholder={t("例如：小刷", "e.g. Xiao Shua")}
                    className="h-11 w-full rounded-xl border border-line bg-surface-2/50 pl-9 pr-3 text-sm outline-none focus:border-primary"
                  />
                </div>
              </label>
            ) : null}

            {tab !== "local" ? (
              <label className="block text-xs font-semibold">
                {t("邮箱", "Email")}
                <div className="relative mt-1">
                  <Mail size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                  <input
                    type="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    autoComplete="email"
                    placeholder="you@example.com"
                    className="h-11 w-full rounded-xl border border-line bg-surface-2/50 pl-9 pr-3 text-sm outline-none focus:border-primary"
                  />
                </div>
              </label>
            ) : null}

            <label className="block text-xs font-semibold">
              {t("密码", "Password")}
              <div className="relative mt-1">
                <LockKeyhole size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
                <input
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete={tab === "login" ? "current-password" : "new-password"}
                  placeholder={tab === "register" || localMode === "register" ? t("至少 8 位", "At least 8 characters") : t("输入密码", "Your password")}
                  className="h-11 w-full rounded-xl border border-line bg-surface-2/50 pl-9 pr-3 text-sm outline-none focus:border-primary"
                />
              </div>
            </label>
            {tab === "register" || (tab === "local" && localMode === "register") ? (
              <label className="block text-xs font-semibold">
                {t("确认密码", "Confirm password")}
                <input
                  type="password"
                  value={confirm}
                  onChange={(event) => setConfirm(event.target.value)}
                  autoComplete="new-password"
                  className="mt-1 h-11 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
                />
              </label>
            ) : tab === "login" ? (
              <div className="text-right">
                <Link href="/forgot-password" className="text-[11px] text-primary underline-offset-2 hover:underline">
                  {t("忘记密码？", "Forgot password?")}
                </Link>
              </div>
            ) : null}

            {tab === "register" || (tab === "local" && localMode === "register") ? (
              <div className="space-y-2 rounded-xl bg-surface-2/50 p-3 text-[11px] text-muted">
                <label className="flex items-start gap-2">
                  <input type="checkbox" checked={privacy} onChange={(e) => setPrivacy(e.target.checked)} className="mt-0.5" />
                  <span>
                    {t("我已阅读并接受", "I accept")}{" "}
                    <Link href="/privacy" className="text-primary underline-offset-2 hover:underline">{t("隐私通知", "Privacy")}</Link>
                  </span>
                </label>
                <label className="flex items-start gap-2">
                  <input type="checkbox" checked={terms} onChange={(e) => setTerms(e.target.checked)} className="mt-0.5" />
                  <span>
                    {t("我已阅读并接受", "I accept")}{" "}
                    <Link href="/terms" className="text-primary underline-offset-2 hover:underline">{t("服务条款", "Terms")}</Link>
                  </span>
                </label>
                <label className="flex items-start gap-2">
                  <input type="checkbox" checked={refund} onChange={(e) => setRefund(e.target.checked)} className="mt-0.5" />
                  <span>
                    {t("我已阅读", "I have read")}{" "}
                    <Link href="/refund" className="text-primary underline-offset-2 hover:underline">{t("退款条款", "Refund policy")}</Link>
                    {t("（当前内测免费）", " (free during beta)")}
                  </span>
                </label>
              </div>
            ) : null}

            {error ? <p className="rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p> : null}

            <Button className="h-11 w-full" disabled={loading} onClick={() => void submit()}>
              {loading
                ? t("处理中…", "Working…")
                : tab === "login"
                  ? t("登录", "Log in")
                  : tab === "register"
                    ? t("注册并进入", "Create account")
                    : localMode === "login"
                      ? t("本机登录", "Local sign in")
                      : t("创建本机账户", "Create local account")}
              <ArrowRight size={15} />
            </Button>
          </div>

          <div className="my-4 flex items-center gap-2 text-[11px] text-muted">
            <span className="h-px flex-1 bg-line" /> {t("或者", "or")} <span className="h-px flex-1 bg-line" />
          </div>

          <Button variant="outline" className="h-11 w-full" disabled={anonymousLoading} onClick={() => void tryAnonymous()}>
            <ShieldCheck size={15} />
            {anonymousLoading ? t("准备中…", "Preparing…") : t("先匿名体验（可稍后绑定邮箱）", "Try as guest (link email later)")}
          </Button>

          <p className="mt-4 text-center text-[10px] leading-relaxed text-muted">
            {t("当前为 MVP 内测，免费使用。AI 内容会标注 AI 身份；不保证完全正确，请核对来源。", "MVP beta, free to use. AI content is labeled and may be wrong; check sources.")}
          </p>
        </div>

        <div className="mt-4 flex flex-wrap justify-center gap-3 text-[11px] text-muted">
          <Link href="/privacy" className="hover:text-ink">{t("隐私通知", "Privacy")}</Link>
          <Link href="/terms" className="hover:text-ink">{t("服务条款", "Terms")}</Link>
          <Link href="/refund" className="hover:text-ink">{t("退款条款", "Refund policy")}</Link>
          <Link href="/setup" className="hover:text-ink">{t("导入 AI Key", "Add AI key")}</Link>
        </div>
      </div>
    </div>
  );
}
