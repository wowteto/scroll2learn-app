"use client";

import { BadgeCheck, Mail, RefreshCw } from "lucide-react";
import { useState } from "react";

import { useApp } from "@/components/providers/app-provider";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";

export function EmailVerificationBanner() {
  const { user, requestEmailVerification, confirmEmailVerification, showToast } = useApp();
  const [open, setOpen] = useState(false);
  const [devCode, setDevCode] = useState("");
  const [code, setCode] = useState("");
  const [sending, setSending] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");

  if (!user || user.account_type !== "email" || user.email_verified) return null;

  async function send() {
    setSending(true);
    setError("");
    try {
      const result = await requestEmailVerification();
      setDevCode(result.dev_code || "");
      showToast(result.sent ? "验证码已发到邮箱" : "开发模式：验证码已显示", "success");
    } catch (err) {
      setError(err instanceof Error ? err.message : "发送失败");
    } finally {
      setSending(false);
    }
  }

  async function confirm() {
    if (code.trim().length !== 6) {
      setError("请输入 6 位验证码");
      return;
    }
    setConfirming(true);
    setError("");
    try {
      await confirmEmailVerification(code.trim());
      setOpen(false);
      setCode("");
      setDevCode("");
      showToast("邮箱已验证", "success");
    } catch (err) {
      setError(err instanceof Error ? err.message : "验证失败");
    } finally {
      setConfirming(false);
    }
  }

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2 rounded-2xl border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
        <Mail size={14} />
        <span>邮箱还未验证：{user.email}</span>
        <Button size="sm" variant="outline" className="ml-auto" onClick={() => setOpen(true)}>
          <BadgeCheck size={13} /> 验证邮箱
        </Button>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogTitle>验证邮箱</DialogTitle>
          <DialogDescription>验证后账户更安全，也用于未来找回密码。</DialogDescription>
          <div className="mt-4 space-y-3">
            <div className="rounded-xl bg-surface-2 p-3 text-xs text-muted">
              发送到：{user.email}
              <Button size="sm" className="ml-2" disabled={sending} onClick={() => void send()}>
                {sending ? <RefreshCw size={13} className="animate-spin" /> : <Mail size={13} />}
                {sending ? "发送中" : "发送验证码"}
              </Button>
            </div>
            {devCode ? (
              <div className="rounded-xl bg-primary-soft p-3 text-center text-sm">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-primary">开发模式验证码</p>
                <p className="mt-1 text-2xl font-bold tracking-[0.3em] text-primary">{devCode}</p>
              </div>
            ) : null}
            <input
              value={code}
              onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
              placeholder="输入 6 位验证码"
              inputMode="numeric"
              className="h-11 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-center text-lg tracking-[0.3em] outline-none focus:border-primary"
            />
            {error ? <p className="rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p> : null}
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setOpen(false)}>稍后</Button>
              <Button disabled={confirming} onClick={() => void confirm()}>
                {confirming ? "验证中" : "确认验证"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
