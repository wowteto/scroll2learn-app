"use client";

import { KeyRound, WifiOff } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

type Status = {
  provider: string;
  model: string;
  offline: boolean;
  source: "local" | "env" | "none" | string;
  key_hint?: string;
};

export function AIStatusBanner() {
  const { t } = useI18n();
  const [status, setStatus] = useState<Status | null>(null);

  const load = useCallback(async () => {
    try {
      setStatus(await apiFetch<Status>("/ai/status"));
    } catch {
      setStatus(null);
    }
  }, []);

  useEffect(() => {
    void load();
    const handler = () => void load();
    window.addEventListener("shuaxue:ai-updated", handler);
    return () => window.removeEventListener("shuaxue:ai-updated", handler);
  }, [load]);

  if (!status || !status.offline) return null;

  return (
    <div className="mb-3 flex flex-wrap items-center gap-2 rounded-2xl border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
      <WifiOff size={14} />
      <span>{t("离线模式：还没有导入自己的 Key，新 AI 内容不会生成（历史内容照常可刷）。", "Offline: no key yet, so new AI content is paused. Past cards still work.")}</span>
      <Button asChild size="sm" variant="outline" className="ml-auto">
        <Link href="/setup">
          <KeyRound size={13} /> {t("导入我的 Key", "Add my key")}
        </Link>
      </Button>
    </div>
  );
}
