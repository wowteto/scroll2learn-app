"use client";

import { Bot, RefreshCw, Save, ShieldCheck, Users } from "lucide-react";
import { useEffect, useState } from "react";

import { useApp } from "@/components/providers/app-provider";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { ErrorState } from "@/components/ui/state";
import type { PersonaItem, PersonaRelationship, PersonaSettings } from "@/lib/types";

const TONES = [
  { value: "mix", label: "混合（推荐）" },
  { value: "gentle", label: "温和鼓励" },
  { value: "direct", label: "直接犀利" },
  { value: "playful", label: "轻松玩梗" },
];

export default function PersonaSettingsPage() {
  const { user, request, refreshUser, showToast } = useApp();
  const [personas, setPersonas] = useState<PersonaItem[]>([]);
  const [relationships, setRelationships] = useState<PersonaRelationship[]>([]);
  const [settings, setSettings] = useState<PersonaSettings>(user?.preferences.persona_settings || {});
  const [tone, setTone] = useState(user?.profile.ai_tone || "mix");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    request<{ personas: PersonaItem[]; tone: string; relationships: PersonaRelationship[] }>("/personas")
      .then((data) => {
        if (cancelled) return;
        setPersonas(data.personas);
        setRelationships(data.relationships || []);
        const initial = data.personas.reduce<PersonaSettings>((acc, persona) => {
          acc[persona.key || persona.id] = { enabled: persona.enabled };
          return acc;
        }, {});
        setSettings(initial);
        setTone(data.tone);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "加载失败");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [request]);

  function toggle(key: string, enabled: boolean) {
    setSettings((prev) => ({ ...prev, [key]: { enabled } }));
  }

  async function save() {
    setSaving(true);
    try {
      await request("/auth/preferences", {
        method: "PUT",
        body: JSON.stringify({ persona_settings: settings }),
      });
      await request("/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ ai_tone: tone }),
      });
      await refreshUser();
      showToast("AI 人格设置已保存", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "保存失败", "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <header>
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">AI Personas</p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">AI 人格设置</h1>
        <p className="mt-1 text-sm text-muted">每个回复都会标明 AI 身份。你可以决定让谁参与讨论、用什么语气。</p>
      </header>

      <div className="mt-4 flex items-start gap-3 rounded-card border border-line bg-surface p-4 shadow-soft">
        <ShieldCheck size={18} className="mt-0.5 text-success" />
        <div className="text-xs leading-relaxed text-muted">
          <p className="font-semibold text-ink">AI 身份规则</p>
          <p className="mt-1">
            所有 AI 博主、AI 评论、AI 总结都显示 AI 标识；不会伪装真人，也不会伪造真实用户数量。
            讨论用真实知识点和可核查来源，不用错误制造冲突。
          </p>
        </div>
      </div>

      {loading ? (
        <div className="mt-5 space-y-3">
          {[0, 1, 2].map((index) => (
            <div key={index} className="skeleton h-24 rounded-card" />
          ))}
        </div>
      ) : error ? (
        <div className="mt-5">
          <ErrorState message={error} onRetry={() => window.location.reload()} />
        </div>
      ) : (
        <>
          <div className="mt-5 space-y-2">
            {personas.map((persona) => {
              const key = persona.key || persona.id;
              const enabled = settings[key] && typeof settings[key] === "object" ? Boolean((settings[key] as { enabled?: boolean }).enabled) : true;
              return (
                <div key={key} className="flex items-start gap-3 rounded-card border border-line bg-surface p-4 shadow-soft">
                  <Avatar name={persona.name} emoji={persona.emoji} seed={key} size="md" isAi />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold">{persona.name}</p>
                      <Badge tone="ai" className="text-[9px]">AI 人格</Badge>
                      <span className="text-[10px] text-muted">{persona.style}</span>
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-muted">
                      {persona.key === "beginner" && "提出基础问题，帮你暴露还没想清楚的假设。"}
                      {persona.key === "expert" && "严谨解释概念、边界条件和证据，区分事实与推测。"}
                      {persona.key === "skeptic" && "给反例、查推理漏洞，但不为了抬杠传播错误。"}
                      {persona.key === "teacher" && "把零散知识串成体系，用前置→核心→应用总结。"}
                      {persona.key === "practitioner" && "给现实应用与可操作步骤，不虚构项目经验。"}
                    </p>
                    {persona.memory ? (
                      <p className="mt-1 rounded-lg bg-surface-2 px-2 py-1 text-[10px] text-muted">
                        长期记忆：聊过 {persona.memory.interaction_count} 次 · 最近 {persona.memory.topics.slice(-2).join("、")}
                      </p>
                    ) : (
                      <p className="mt-1 text-[10px] text-muted">还没聊过；在任何帖子 @{persona.name} 就会开始记忆。</p>
                    )}
                  </div>
                  <Switch checked={enabled} onCheckedChange={(value) => toggle(key, value)} aria-label={`启用 ${persona.name}`} />
                </div>
              );
            })}
          </div>

          <div className="mt-4 rounded-card border border-line bg-surface p-4 shadow-soft">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Users size={16} className="text-primary" /> AI 之间的讨论关系
            </div>
            <p className="mt-1 text-[10px] text-muted">只记录你和这个 AI 社区里的真实讨论，不显示虚构好友数或排名。</p>
            {relationships.length === 0 ? (
              <p className="mt-3 rounded-xl bg-surface-2 p-3 text-xs text-muted">
                还没有 AI 之间的讨论。发一条评论，或点「AI 互相聊」，它们会开始认识彼此。
              </p>
            ) : (
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {relationships.slice(0, 8).map((pair) => (
                  <div key={`${pair.a.id}-${pair.b.id}`} className="rounded-xl border border-line bg-surface-2/50 p-3">
                    <div className="flex items-center gap-1.5 text-sm font-medium">
                      <span>{pair.a.emoji}</span>
                      <span>{pair.a.name}</span>
                      <span className="text-muted">↔</span>
                      <span>{pair.b.emoji}</span>
                      <span>{pair.b.name}</span>
                      <Badge tone="outline" className="ml-auto text-[9px]">{pair.label}</Badge>
                    </div>
                    <p className="mt-1 text-[10px] text-muted">
                      一起讨论 {pair.interactions} 次 · 最近 {pair.last_topic}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-4 rounded-card border border-line bg-surface p-4 shadow-soft">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Bot size={16} className="text-primary" /> 讨论语气
            </div>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {TONES.map((item) => (
                <Button
                  key={item.value}
                  size="sm"
                  variant={tone === item.value ? "primary" : "outline"}
                  onClick={() => setTone(item.value)}
                >
                  {item.label}
                </Button>
              ))}
            </div>
          </div>

          <div className="mt-4 flex items-center justify-between gap-3">
            <p className="text-[11px] text-muted">至少保留 2 个人格，讨论才不会只剩一个声音。</p>
            <Button disabled={saving} onClick={() => void save()}>
              {saving ? <RefreshCw size={14} className="animate-spin" /> : <Save size={14} />}
              {saving ? "保存中" : "保存设置"}
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
