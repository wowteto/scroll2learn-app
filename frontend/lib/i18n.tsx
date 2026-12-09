"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Lang = "zh" | "en";

const STORAGE_KEY = "shuaxue_lang";

type I18nValue = {
  lang: Lang;
  setLang: (next: Lang) => void;
  toggle: () => void;
  t: (zh: string, en: string) => string;
};

const I18nContext = createContext<I18nValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("zh");

  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "en" || stored === "zh") {
      setLangState(stored);
      document.documentElement.lang = stored === "en" ? "en" : "zh-CN";
    }
  }, []);

  function setLang(next: Lang) {
    setLangState(next);
    localStorage.setItem(STORAGE_KEY, next);
    document.documentElement.lang = next === "en" ? "en" : "zh-CN";
  }

  const value: I18nValue = {
    lang,
    setLang,
    toggle: () => setLang(lang === "zh" ? "en" : "zh"),
    t: (zh, en) => (lang === "en" ? en : zh),
  };

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (value === null) {
    // 未挂载 Provider 时退回中文，避免任何页面崩掉
    return { lang: "zh", setLang: () => undefined, toggle: () => undefined, t: (zh) => zh };
  }
  return value;
}
