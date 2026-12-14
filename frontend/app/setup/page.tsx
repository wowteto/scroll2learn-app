"use client";

import { CheckCircle2, CircleSlash, KeyRound, Plus, RefreshCw, Trash2, Zap } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { LogoMark } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

type ProviderEntry = {
  id: string;
  kind: string;
  kind_label: string;
  label: string;
  base_url: string;
  model: string;
  models: string[];
  timeout_seconds: number;
  key_set: boolean;
  key_hint: string;
};

type State = {
  local: {
    providers: ProviderEntry[];
    active_provider_id: string;
    active_model: string;
    broken: boolean;
    path: string;
  };
  effective: {
    kind: string;
    kind_label: string;
    label: string;
    name: string;
    model: string;
    offline: boolean;
    note: string;
    source: string;
  };
};

type Kind = {
  kind: "openai" | "anthropic" | "ollama" | "offline";
  label: string;
  default_base_url: string;
  default_model: string;
  needs_key: boolean;
  note: string;
};

type TestResult = { ok: boolean; latency_ms: number; reply?: string; error?: string; error_kind?: string };

export default function SetupPage() {
  const { t, lang } = useI18n();
  const [state, setState] = useState<State | null>(null);
  const [kinds, setKinds] = useState<Kind[]>([]);
  const [presets, setPresets] = useState<Array<{ id: string; label: string; kind: string; base_url: string; default_model: string; docs: string; note: string }>>([]);
  const [expanded, setExpanded] = useState(false);
  const [kind, setKind] = useState<Kind["kind"]>("openai");
  const [label, setLabel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("");
  const [timeoutSeconds, setTimeoutSeconds] = useState(45);
  const [activeModel, setActiveModel] = useState("");
  const [busy, setBusy] = useState("");
  const [tests, setTests] = useState<Record<string, TestResult>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [ownerToken, setOwnerToken] = useState("");
  const [discovered, setDiscovered] = useState<string[]>([]);
  const [discovering, setDiscovering] = useState(false);
  const [discoverError, setDiscoverError] = useState("");

  useEffect(() => {
    setOwnerToken(localStorage.getItem("shuaxue_owner") || "");
  }, []);

  const call = useCallback(
    <T,>(path: string, options: RequestInit = {}) =>
      apiFetch<T>(path, {
        ...options,
        headers: {
          ...(options.headers || {}),
          ...(ownerToken ? { "X-Admin-Token": ownerToken } : {}),
        },
      }),
    [ownerToken],
  );

  const load = useCallback(async () => {
    try {
      const [data, catalog, vendor] = await Promise.all([
        call<State>("/providers"),
        call<{ kinds: Kind[] }>("/providers/kinds"),
        call<{ providers: Array<{ id: string; label: string; kind: string; base_url: string; default_model: string; docs: string; note: string }> }>("/providers/catalog"),
      ]);
      setState(data);
      setKinds(catalog.kinds);
      setPresets(vendor.providers);
      const active = data.local.providers.find((item) => item.id === data.local.active_provider_id);
      setActiveModel((prev) => prev || active?.model || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("读取本机配置失败", "Could not read local config"));
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  function pickKind(next: Kind["kind"]) {
    const meta = kinds.find((item) => item.kind === next);
    setKind(next);
    setBaseUrl(meta?.default_base_url || "");
    setModel(meta?.default_model || "");
    setApiKey("");
    setLabel("");
    setError("");
  }

  async function create() {
    setBusy("create");
    setError("");
    setNotice("");
    try {
      const data = await call<State>("/providers", {
        method: "POST",
        body: JSON.stringify({
          kind,
          label: label.trim() || undefined,
          base_url: baseUrl.trim() || undefined,
          api_key: apiKey.trim() || undefined,
          model: model.trim() || undefined,
          timeout_seconds: timeoutSeconds,
        }),
      });
      setState(data);
      const active = data.local.providers.find((item) => item.id === data.local.active_provider_id);
      setActiveModel(active?.model || "");
      setExpanded(false);
      setApiKey("");
      setNotice(t("已保存这个 Provider", "Provider saved"));
      window.dispatchEvent(new Event("shuaxue:ai-updated"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("保存失败", "Save failed"));
    } finally {
      setBusy("");
    }
  }

  async function activate(entry: ProviderEntry, nextModel?: string) {
    setBusy(`activate:${entry.id}`);
    setError("");
    try {
      const data = await call<State>(`/providers/${entry.id}/activate`, {
        method: "POST",
        body: JSON.stringify({ model: nextModel || undefined }),
      });
      setState(data);
      setActiveModel(nextModel || entry.model || "");
      setNotice(`${t("当前使用：", "Active: ")}${entry.label || entry.kind_label}`);
      window.dispatchEvent(new Event("shuaxue:ai-updated"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("切换失败", "Switch failed"));
    } finally {
      setBusy("");
    }
  }

  async function test(entry: ProviderEntry) {
    setBusy(`test:${entry.id}`);
    setError("");
    try {
      const result = await call<TestResult>(`/providers/${entry.id}/test`, {
        method: "POST",
        headers: { "X-Requested-With": "shuaxue" },
      });
      setTests((prev) => ({ ...prev, [entry.id]: result }));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("测试失败", "Test failed"));
    } finally {
      setBusy("");
    }
  }

  async function remove(entry: ProviderEntry) {
    setBusy(`delete:${entry.id}`);
    setError("");
    try {
      const data = await call<State>(`/providers/${entry.id}`, { method: "DELETE" });
      setState(data);
      setNotice(t("已删除", "Deleted"));
      window.dispatchEvent(new Event("shuaxue:ai-updated"));
    } catch (err) {
      setError(err instanceof Error ? err.message : t("删除失败", "Delete failed"));
    } finally {
      setBusy("");
    }
  }

  async function fetchModels(entry: ProviderEntry) {
    setBusy(`models:${entry.id}`);
    try {
      const data = await call<{ models: string[]; note?: string }>(`/providers/${entry.id}/models`);
      await load();
      setNotice(
        data.models.length
          ? `${t("找到 ", "Found ")}${data.models.length}${t(" 个模型", " models")}`
          : data.note || t("没有模型列表", "No model list"),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : t("取模型失败", "Could not fetch models"));
    } finally {
      setBusy("");
    }
  }

  const effective = state?.effective;
  const activeEntry = state?.local.providers.find((item) => item.id === state.local.active_provider_id);

  async function pullModels() {
    setDiscovering(true);
    setDiscoverError("");
    try {
      const data = await call<{ ok: boolean; models: string[]; error?: string }>("/providers/discover", {
        method: "POST",
        body: JSON.stringify({ base_url: baseUrl.trim() || undefined, api_key: apiKey.trim() || undefined, kind: kind === "ollama" ? "ollama" : "openai" }),
      });
      if (!data.ok) {
        setDiscoverError(data.error || t("拉取失败", "Could not fetch models"));
        setDiscovered([]);
      } else {
        setDiscovered(data.models);
        if (data.models[0]) setModel(data.models[0]);
        setNotice(`${t("已拉取 ", "Found ")}${data.models.length}${t(" 个模型", " models")}`);
      }
    } catch (err) {
      setDiscoverError(err instanceof Error ? err.message : t("拉取失败", "Could not fetch models"));
    } finally {
      setDiscovering(false);
    }
  }

  function applyPreset(item: (typeof presets)[number]) {
    setKind((item.kind === "anthropic" ? "anthropic" : item.kind === "ollama" ? "ollama" : "openai") as Kind["kind"]);
    setBaseUrl(item.base_url);
    setModel(item.default_model);
    setApiKey("");
    setLabel(item.label);
    setError("");
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex items-center gap-3">
        <LogoMark size={30} />
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t("AI Provider 管理", "AI providers")}</h1>
          <p className="mt-1 text-sm text-muted">
            {t("开源版本不内置 Key。你的 Key 只存在这台电脑上（", "Open source ships with no keys. Yours stays on this computer (")}
            {state?.local.path || "local_config.json"}
            {t("），不会上传，也不会明文显示。", "), never uploaded and never shown in full.")}
          </p>
        </div>
      </div>

      <div className="rounded-card border border-line bg-surface p-4 shadow-soft">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={cn(
              "rounded-full px-2.5 py-1 text-[11px] font-semibold",
              effective?.offline ? "bg-warning/15 text-warning" : "bg-success/15 text-success",
            )}
          >
            {effective
              ? effective.offline
                ? t("离线模式", "Offline")
                : `${t("已连接 · ", "Connected · ")}${lang === "en" ? effective.kind : effective.kind_label || effective.kind}`
              : t("读取中", "Loading")}
          </span>
          {effective && !effective.offline ? <span className="text-xs text-muted">{effective.model}</span> : null}
          {effective?.source === "env" ? (
            <span className="text-[11px] text-muted">{t("（来自 .env）", "(from .env)")}</span>
          ) : null}
        </div>
        {effective?.note ? <p className="mt-2 text-xs text-muted">{effective.note}</p> : null}
        {state?.local.broken ? (
          <p className="mt-2 text-xs text-danger">
            {t("本机配置文件损坏：删掉 ", "Local config is broken: delete ")}
            {state.local.path}
            {t(" 或重新导入。", " or import again.")}
          </p>
        ) : null}
      </div>

      {activeEntry && !effective?.offline ? (
        <div className="mt-3 flex flex-wrap items-end gap-2 rounded-2xl border border-line bg-surface-2/40 p-3">
          <label className="flex-1 text-xs font-semibold">
            {t("当前模型", "Current model")}
            <input
              value={activeModel}
              onChange={(event) => setActiveModel(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void activate(activeEntry, activeModel.trim());
              }}
              placeholder={t("模型名", "Model name")}
              className="mt-1 h-10 w-full rounded-xl border border-line bg-surface px-3 text-sm outline-none focus:border-primary"
            />
          </label>
          <Button
            variant="outline"
            className="h-10"
            disabled={busy !== "" || !activeModel.trim()}
            onClick={() => void activate(activeEntry, activeModel.trim())}
          >
            {t("切换模型", "Switch model")}
          </Button>
          <Button variant="ghost" className="h-10" disabled={busy !== ""} onClick={() => void fetchModels(activeEntry)}>
            <RefreshCw size={13} /> {t("取模型列表", "Fetch models")}
          </Button>
        </div>
      ) : null}

      <div className="mt-5 space-y-2">
        {state?.local.providers.length ? (
          state.local.providers.map((entry) => {
            const isActive = entry.id === state.local.active_provider_id;
            const result = tests[entry.id];
            return (
              <div
                key={entry.id}
                className={cn(
                  "rounded-2xl border p-3 shadow-soft",
                  isActive ? "border-primary bg-primary-soft/40" : "border-line bg-surface",
                )}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold">{entry.label || entry.kind_label}</span>
                  <span className="rounded-full bg-surface-2 px-2 py-0.5 text-[10px] text-muted">{entry.kind_label}</span>
                  {isActive ? (
                    <span className="rounded-full bg-primary/15 px-2 py-0.5 text-[10px] font-semibold text-primary">
                      {t("当前", "Active")}
                    </span>
                  ) : null}
                  <span className="text-[11px] text-muted">{entry.model || t("未填模型", "no model")}</span>
                  <span className="text-[11px] text-muted">
                    {entry.key_set ? `Key ${entry.key_hint}` : t("无 Key", "no key")}
                  </span>
                  <span className="text-[11px] text-muted">{entry.timeout_seconds}s</span>
                  <span className="ml-auto flex gap-1">
                    <Button size="sm" variant="outline" disabled={busy !== ""} onClick={() => void test(entry)}>
                      {busy === `test:${entry.id}` ? t("测试中", "Testing") : t("测试", "Test")}
                    </Button>
                    {!isActive ? (
                      <Button size="sm" variant="ghost" disabled={busy !== ""} onClick={() => void activate(entry)}>
                        <Zap size={12} /> {t("设为当前", "Use this")}
                      </Button>
                    ) : null}
                    <Button size="sm" variant="ghost" disabled={busy !== ""} onClick={() => void remove(entry)}>
                      <Trash2 size={12} />
                    </Button>
                  </span>
                </div>
                {result ? (
                  <div
                    className={cn(
                      "mt-2 rounded-xl px-3 py-2 text-[11px]",
                      result.ok ? "bg-success/10 text-success" : "bg-danger/10 text-danger",
                    )}
                  >
                    {result.ok ? (
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 size={12} /> {t("连接成功 · ", "Connected · ")}
                        {result.latency_ms}ms · {t("回包「", "reply \"")}
                        {result.reply}」
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 break-all">
                        <CircleSlash size={12} /> {t("失败（", "Failed (")}
                        {result.error_kind}）：{result.error}
                      </span>
                    )}
                  </div>
                ) : null}
              </div>
            );
          })
        ) : (
          <div className="rounded-2xl border border-dashed border-line bg-surface p-4 text-xs text-muted">
            {t("还没有 Provider。先加一个，刷学才能生成新的 AI 内容。", "No providers yet. Add one to generate new AI content.")}
          </div>
        )}
      </div>

      {expanded ? (
        <div className="mt-4 space-y-3 rounded-card border border-line bg-surface p-4 shadow-soft">
          {presets.length ? (
            <div>
              <p className="mb-1 text-[11px] font-semibold">{t("常用厂商（点一下自动填网址）", "Popular vendors (click to fill URL)")}</p>
              <div className="flex flex-wrap gap-1">
                {presets.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => applyPreset(item)}
                    className="rounded-full border border-line bg-surface-2 px-2 py-1 text-[10px] hover:border-primary/50"
                    title={item.note}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
              {baseUrl ? (
                <p className="mt-1 break-all text-[10px] text-muted">
                  Base URL: {baseUrl}
                  {presets.find((item) => item.base_url === baseUrl)?.docs ? (
                    <a className="ml-1 text-primary underline-offset-2 hover:underline" href={presets.find((item) => item.base_url === baseUrl)?.docs} target="_blank" rel="noreferrer">
                      {t("获取 Key", "Get key")}
                    </a>
                  ) : null}
                </p>
              ) : null}
            </div>
          ) : null}

          <div className="grid gap-2 sm:grid-cols-2">
            {kinds.map((item) => (
              <button
                key={item.kind}
                type="button"
                onClick={() => pickKind(item.kind)}
                className={cn(
                  "rounded-xl border p-2 text-left",
                  kind === item.kind ? "border-primary bg-primary-soft/50" : "border-line bg-surface hover:border-primary/40",
                )}
              >
                <span className="text-xs font-semibold">{item.label}</span>
                <p className="mt-1 text-[10px] leading-relaxed text-muted">{item.note}</p>
              </button>
            ))}
          </div>

          <label className="block text-xs font-semibold">
            {t("名称（方便自己认）", "Label")}
            <input
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder={t("例如：Groq 免费额度", "e.g. Groq free tier")}
              className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
            />
          </label>

          {kind !== "offline" ? (
            <>
              <label className="block text-xs font-semibold">
                Base URL
                <input
                  value={baseUrl}
                  onChange={(event) => setBaseUrl(event.target.value.trim())}
                  placeholder={t("留空用默认", "Empty = default")}
                  className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 font-mono text-xs outline-none focus:border-primary"
                />
              </label>
              {kind !== "ollama" ? (
                <label className="block text-xs font-semibold">
                  API Key
                  <input
                    type="password"
                    value={apiKey}
                    onChange={(event) => setApiKey(event.target.value)}
                    placeholder={t("粘贴 Key（不会显示）", "Paste key (hidden)")}
                    autoComplete="off"
                    className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
                  />
                </label>
              ) : null}
              <label className="block text-xs font-semibold">
                {t("模型", "Model")}
                <div className="mt-1 flex gap-2">
                  {discovered.length ? (
                    <select
                      value={model}
                      onChange={(event) => setModel(event.target.value)}
                      className="h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
                    >
                      {model && !discovered.includes(model) ? <option value={model}>{model}</option> : null}
                      {discovered.map((name) => (
                        <option key={name} value={name}>{name}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      value={model}
                      onChange={(event) => setModel(event.target.value.trim())}
                      placeholder={kinds.find((item) => item.kind === kind)?.default_model || t("模型名", "Model name")}
                      className="h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
                    />
                  )}
                  {discovered.length ? (
                    <Button type="button" variant="ghost" className="h-10 shrink-0" onClick={() => setDiscovered([])}>
                      {t("手动", "Manual")}
                    </Button>
                  ) : null}
                  <Button type="button" variant="outline" className="h-10 shrink-0" disabled={discovering} onClick={() => void pullModels()}>
                    {discovering ? t("拉取中", "Fetching") : t("拉取模型", "Fetch models")}
                  </Button>
                </div>
                {discoverError ? <p className="mt-1 text-[11px] text-danger">{discoverError}</p> : null}
              </label>
              <label className="block text-xs font-semibold">
                {t("超时（秒，5-180）", "Timeout (sec, 5-180)")}
                <input
                  type="number"
                  min={5}
                  max={180}
                  value={timeoutSeconds}
                  onChange={(event) => setTimeoutSeconds(Number(event.target.value) || 45)}
                  className="mt-1 h-10 w-32 rounded-xl border border-line bg-surface-2/50 px-3 text-sm outline-none focus:border-primary"
                />
              </label>
            </>
          ) : null}

          <div className="flex gap-2">
            <Button disabled={busy !== ""} onClick={() => void create()}>
              {busy === "create" ? t("保存中", "Saving") : t("保存", "Save")}
            </Button>
            <Button variant="ghost" onClick={() => setExpanded(false)}>
              {t("取消", "Cancel")}
            </Button>
          </div>
        </div>
      ) : (
        <Button className="mt-4 h-11" variant="outline" onClick={() => setExpanded(true)}>
          <Plus size={14} /> {t("添加 Provider", "Add provider")}
        </Button>
      )}

      {error ? <p className="mt-3 rounded-xl bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p> : null}
      {notice ? <p className="mt-3 rounded-xl bg-success/10 px-3 py-2 text-xs text-success">{notice}</p> : null}

      <div className="mt-6 rounded-2xl border border-line bg-surface-2/40 p-3 text-[11px] leading-relaxed text-muted">
        <p className="inline-flex items-center gap-1 font-semibold text-ink">
          <KeyRound size={12} /> {t("安全说明", "Security notes")}
        </p>
        <label className="mt-2 block text-[11px] font-semibold">
          所有者令牌（远程页面导入 Key 用；存在这台电脑的浏览器里）
          <input
            value={ownerToken}
            onChange={(event) => {
              setOwnerToken(event.target.value.trim());
              if (event.target.value.trim()) localStorage.setItem("shuaxue_owner", event.target.value.trim());
              else localStorage.removeItem("shuaxue_owner");
            }}
            placeholder="在本机用 /api/providers/owner/token 设置，然后粘贴到这里"
            className="mt-1 h-10 w-full rounded-xl border border-line bg-surface-2/50 px-3 font-mono text-xs outline-none focus:border-primary"
          />
        </label>
        <p className="mt-1">
          {t(
            "Key 只保存在本机后端，页面只显示末尾 4 位；接口响应和错误信息不会回显 Key。Base URL 会做基本校验（拒绝 file://、云元数据地址等）。本项目只使用官方 API，不做抓取登录 Cookie 或绕过供应商订阅限制的接入。",
            "Keys stay in the local backend; the UI only shows the last 4 characters. API responses and errors never echo the key. Base URLs are checked (file:// and cloud metadata blocked). Only official APIs are used; no cookie scraping or subscription bypass.",
          )}
        </p>
      </div>

      <div className="mt-4 flex gap-2">
        <Button asChild variant="ghost" className="h-10">
          <Link href="/">{t("回首页", "Home")}</Link>
        </Button>
        <Button asChild variant="ghost" className="h-10">
          <Link href="/admin">{t("管理后台", "Admin")}</Link>
        </Button>
      </div>
    </div>
  );
}
