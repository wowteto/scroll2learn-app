"use client";

import { Download, FileJson, Package, Upload } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

type Stats = { personas: number; nodes: number; edges: number; pack_posts: number };
type CatalogItem = {
  id: string;
  name: string;
  kind: "persona" | "topic";
  author: string;
  license: string;
  description: string;
  personas: number;
  nodes: number;
  edges: number;
  posts: number;
};
type Pack = { format: string; version: number; kind: string; name?: string };
type ImportResult = {
  ok: boolean;
  kind: string;
  name: string;
  personas?: { created: number; updated: number; skipped: number };
  nodes?: { created: number; updated: number };
  edges?: { created: number; skipped: number };
  posts?: { created: number; skipped: number };
  stats: Stats;
};

const SAMPLE = `{
  "format": "shuaxue-pack",
  "version": 1,
  "kind": "persona",
  "name": "My persona pack",
  "author": "you",
  "license": "CC-BY-4.0",
  "data": {
    "personas": [
      {
        "key": "example-coach",
        "name": "Example coach",
        "emoji": "🎯",
        "style": "teacher",
        "system_prompt": "You are a coach: give one everyday example, then one conclusion."
      }
    ]
  }
}`;

export default function PacksPage() {
  const { t } = useI18n();
  const [stats, setStats] = useState<Stats | null>(null);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [text, setText] = useState("");
  const [overwrite, setOverwrite] = useState(false);
  const [busy, setBusy] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [showSample, setShowSample] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const load = useCallback(async () => {
    try {
      const [home, catalogData] = await Promise.all([
        apiFetch<{ stats: Stats }>("/packs"),
        apiFetch<{ items: CatalogItem[] }>("/packs/catalog"),
      ]);
      setStats(home.stats);
      setCatalog(catalogData.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("读取失败", "Could not load"));
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  async function download(kind: "persona" | "topic") {
    setBusy(`export:${kind}`);
    setError("");
    try {
      const pack = await apiFetch<Pack>(`/packs/export?kind=${kind}`);
      const blob = new Blob([JSON.stringify(pack, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = kind === "persona" ? "shuaxue-persona-pack.json" : "shuaxue-topic-pack.json";
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("导出失败", "Export failed"));
    } finally {
      setBusy("");
    }
  }

  async function pickFile(file: File) {
    try {
      setText(await file.text());
      setError("");
    } catch {
      setError(t("读不到这个文件", "Could not read this file"));
    }
  }

  async function importPayload(payload: unknown) {
    const data = await apiFetch<ImportResult>(`/packs/import?overwrite=${overwrite ? "true" : "false"}`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setResult(data);
    setStats(data.stats);
    window.dispatchEvent(new Event("shuaxue:ai-updated"));
  }

  async function doImport() {
    setBusy("import");
    setError("");
    setResult(null);
    let payload: unknown;
    try {
      payload = JSON.parse(text);
    } catch {
      setError(t("不是合法 JSON，检查一下括号和逗号", "Not valid JSON — check brackets and commas"));
      setBusy("");
      return;
    }
    try {
      await importPayload(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("导入失败", "Import failed"));
    } finally {
      setBusy("");
    }
  }

  async function importOfficial(item: CatalogItem) {
    setBusy(`official:${item.id}`);
    setError("");
    setResult(null);
    try {
      const pack = await apiFetch<Pack>(`/packs/catalog/${item.id}`);
      await importPayload(pack);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("导入失败", "Import failed"));
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">{t("人格包 / 知识包", "Persona & topic packs")}</h1>
        <p className="mt-1 text-sm text-muted">
          {t(
            "纯 JSON 的可移植包：可以放进 git、论坛或发给朋友。包里不含任何 Key 或私人数据。",
            "Portable plain-JSON packs: commit them, post them, send them. No keys, no personal data.",
          )}
        </p>
      </div>

      {stats ? (
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {[
            [t("人格", "Personas"), stats.personas],
            [t("知识节点", "Nodes"), stats.nodes],
            [t("节点关系", "Links"), stats.edges],
            [t("包里导入的卡", "Imported cards"), stats.pack_posts],
          ].map(([label, value]) => (
            <div key={String(label)} className="rounded-2xl border border-line bg-surface p-3">
              <p className="text-[11px] text-muted">{label}</p>
              <p className="mt-1 text-xl font-bold">{value}</p>
            </div>
          ))}
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="outline" className="h-10" disabled={busy !== ""} onClick={() => void download("persona")}>
          <Download size={14} /> {t("导出人格包", "Export persona pack")}
        </Button>
        <Button variant="outline" className="h-10" disabled={busy !== ""} onClick={() => void download("topic")}>
          <Download size={14} /> {t("导出知识包", "Export topic pack")}
        </Button>
        <Button variant="ghost" className="h-10" onClick={() => setShowSample((prev) => !prev)}>
          <FileJson size={14} /> {showSample ? t("收起格式示例", "Hide format") : t("看格式示例", "Show format")}
        </Button>
      </div>

      {showSample ? (
        <pre className="mt-3 max-h-72 overflow-auto rounded-2xl border border-line bg-surface-2/60 p-3 text-[11px] leading-relaxed">
          {SAMPLE}
        </pre>
      ) : null}

      {catalog.length ? (
        <div className="mt-5">
          <div className="mb-2 flex items-end justify-between gap-2">
            <p className="text-sm font-semibold">{t("官方包（点一下就能用）", "Official packs (one click)")}</p>
            <span className="text-[11px] text-muted">{t("内容许可 CC-BY-4.0", "Content license CC-BY-4.0")}</span>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {catalog.map((item) => (
              <div key={item.id} className="flex flex-col rounded-2xl border border-line bg-surface p-3 shadow-soft">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold">{item.name}</span>
                  <span className="rounded-full bg-surface-2 px-2 py-0.5 text-[10px] text-muted">
                    {item.kind === "persona" ? t("人格包", "Persona pack") : t("知识包", "Topic pack")}
                  </span>
                </div>
                <p className="mt-1 flex-1 text-[11px] leading-relaxed text-muted">{item.description}</p>
                <p className="mt-1 text-[10px] text-muted">
                  {item.kind === "persona"
                    ? `${item.personas}${t(" 个人格", " personas")}`
                    : `${item.nodes}${t(" 节点", " nodes")} · ${item.edges}${t(" 关系", " links")} · ${item.posts}${t(" 张卡", " cards")}`}
                  {" · "}
                  {item.author}
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-2 self-start"
                  disabled={busy !== ""}
                  onClick={() => void importOfficial(item)}
                >
                  <Package size={13} /> {busy === `official:${item.id}` ? t("导入中", "Importing") : t("一键导入", "One-click import")}
                </Button>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      <div className="mt-5 rounded-card border border-line bg-surface p-4 shadow-soft">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold">{t("导入一个包", "Import a pack")}</span>
          <input
            ref={fileRef}
            type="file"
            accept="application/json,.json"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void pickFile(file);
              event.target.value = "";
            }}
          />
          <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()}>
            <Package size={13} /> {t("选 .json 文件", "Choose .json")}
          </Button>
          <label className="ml-auto flex items-center gap-1 text-[11px] text-muted">
            <input type="checkbox" checked={overwrite} onChange={(event) => setOverwrite(event.target.checked)} />
            {t("覆盖同名 key（谨慎）", "Overwrite same key (careful)")}
          </label>
        </div>

        <textarea
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder={t("也可以直接粘贴包的 JSON…", "Or paste pack JSON…")}
          rows={8}
          className="mt-3 w-full rounded-xl border border-line bg-surface-2/40 p-3 font-mono text-[11px] outline-none focus:border-primary"
        />

        <div className="mt-3 flex flex-wrap gap-2">
          <Button className="h-10" disabled={busy !== "" || !text.trim()} onClick={() => void doImport()}>
            <Upload size={14} /> {busy === "import" ? t("导入中", "Importing") : t("导入", "Import")}
          </Button>
          <Button variant="ghost" className="h-10" onClick={() => setText(SAMPLE)}>
            {t("填入示例", "Fill sample")}
          </Button>
          <Button variant="ghost" className="h-10" onClick={() => setText("")}>
            {t("清空", "Clear")}
          </Button>
        </div>

        {result ? (
          <div className="mt-3 rounded-xl bg-success/10 px-3 py-2 text-[11px] text-success">
            <p className="font-semibold">
              {t("导入成功：", "Imported: ")}
              {result.name}（{result.kind}）
            </p>
            <p className="mt-1 text-muted">
              {result.personas
                ? `${t("人格 新增 ", "personas new ")}${result.personas.created}${t(" / 更新 ", " / updated ")}${result.personas.updated}${t(" / 跳过 ", " / skipped ")}${result.personas.skipped}`
                : `${t("节点 新增 ", "nodes new ")}${result.nodes?.created ?? 0}${t(" / 更新 ", " / updated ")}${result.nodes?.updated ?? 0}${t("；关系 新增 ", "; links new ")}${result.edges?.created ?? 0}${t(" / 跳过 ", " / skipped ")}${result.edges?.skipped ?? 0}${t("；卡片 新增 ", "; cards new ")}${result.posts?.created ?? 0}${t(" / 跳过 ", " / skipped ")}${result.posts?.skipped ?? 0}`}
            </p>
          </div>
        ) : null}

        {error ? <p className={cn("mt-3 rounded-xl bg-danger/10 px-3 py-2 text-[11px] text-danger")}>{error}</p> : null}
      </div>

      <div className="mt-5 rounded-2xl border border-line bg-surface-2/40 p-3 text-[11px] leading-relaxed text-muted">
        <p className="font-semibold text-ink">{t("规则", "Rules")}</p>
        <p className="mt-1">
          {t(
            "幂等：人格按 key、节点按 slug、卡片按「标题 + 领域」去重，同一个包重复导入不会翻倍。覆盖同名 key 需要显式勾选。导入的卡片标记为 pack:包名，方便追溯。导出的知识包只包含公开卡片，私人教材卡片不会出本机。",
            "Idempotent: personas by key, nodes by slug, cards by title+domain, so re-importing never duplicates. Overwriting a key needs an explicit checkbox. Imported cards are tagged pack:<name>. Exports only include public cards; private material cards never leave this machine.",
          )}
        </p>
      </div>

      <div className="mt-4 flex gap-2">
        <Button asChild variant="ghost" className="h-10">
          <Link href="/">{t("回首页", "Home")}</Link>
        </Button>
        <Button asChild variant="ghost" className="h-10">
          <Link href="/setup">{t("AI Provider", "AI providers")}</Link>
        </Button>
      </div>
    </div>
  );
}
