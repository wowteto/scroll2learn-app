"use client";

import Link from "next/link";
import { useState } from "react";

import { apiFetch } from "@/lib/api";
import { LogoMark } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [step, setStep] = useState<"request" | "confirm" | "done">("request");
  const [devCode, setDevCode] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function requestCode() {
    setError("");
    setLoading(true);
    try {
      const result = await apiFetch<{ message: string; dev_code?: string }>("/auth/password-reset/request", {
        method: "POST",
        body: JSON.stringify({ email: email.trim() }),
      });
      setMessage(result.message);
      setDevCode(result.dev_code || "");
      setStep("confirm");
    } catch (err) {
      setError(err instanceof Error ? err.message : "发送失败");
    } finally {
      setLoading(false);
    }
  }

  async function confirmReset() {
    setError("");
    if (newPassword.length < 8) {
      setError("新密码至少 8 位");
      return;
    }
    setLoading(true);
    try {
      await apiFetch("/auth/password-reset/confirm", {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), code: code.trim(), new_password: newPassword }),
      });
      setStep("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "重置失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <div className="mb-6 flex items-center gap-2">
        <LogoMark size={30} />
        <Link href="/" className="text-sm text-muted hover:text-ink">回登录页</Link>
      </div>
      <h1 className="text-2xl font-bold tracking-tight">找回密码</h1>
      <p className="mt-1 text-sm text-muted">输入注册邮箱，收到验证码后设置新密码。</p>

      <div className="mt-5 rounded-card border border-line bg-surface p-5 shadow-soft">
        {step === "request" ? (
          <>
            <label className="block text-xs font-semibold">
              邮箱
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="mt-1 h-11 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            {error ? <p className="mt-2 rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p> : null}
            <Button className="mt-4 h-11 w-full" disabled={loading} onClick={() => void requestCode()}>
              {loading ? "发送中" : "发送重置验证码"}
            </Button>
          </>
        ) : step === "confirm" ? (
          <>
            <p className="rounded-xl bg-surface-2 p-3 text-xs text-muted">{message}</p>
            {devCode ? (
              <div className="mt-3 rounded-xl bg-primary-soft p-3 text-center">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-primary">开发模式验证码</p>
                <p className="mt-1 text-2xl font-bold tracking-[0.3em] text-primary">{devCode}</p>
              </div>
            ) : null}
            <label className="mt-3 block text-xs font-semibold">
              验证码
              <input
                value={code}
                onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
                inputMode="numeric"
                className="mt-1 h-11 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-center tracking-[0.3em] outline-none focus:border-primary"
              />
            </label>
            <label className="mt-3 block text-xs font-semibold">
              新密码（至少 8 位）
              <input
                type="password"
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
                className="mt-1 h-11 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
              />
            </label>
            {error ? <p className="mt-2 rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p> : null}
            <Button className="mt-4 h-11 w-full" disabled={loading} onClick={() => void confirmReset()}>
              {loading ? "重置中" : "设置新密码"}
            </Button>
          </>
        ) : (
          <div className="text-center">
            <p className="text-sm font-semibold">密码已重置</p>
            <p className="mt-1 text-xs text-muted">用新密码登录即可。</p>
            <Button asChild className="mt-4">
              <Link href="/">回登录页</Link>
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
