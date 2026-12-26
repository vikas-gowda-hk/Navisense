import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { strings } from "../lib/strings";
import type { Lang, Text } from "../lib/types";

export type StringKey = keyof typeof strings;
export type Translate = (key: StringKey, params?: Record<string, string | number>) => string;
interface I18nValue { lang: Lang; setLang: (lang: Lang) => void; t: Translate; pick: (text: Text) => string; locale: string }

const I18nContext = createContext<I18nValue | null>(null);
const KEY = "navisense.lang";

function firstLanguage(): Lang {
  try { const saved = localStorage.getItem(KEY); if (saved === "en" || saved === "kn") return saved; } catch { /* no storage */ }
  return navigator.language.startsWith("kn") ? "kn" : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(firstLanguage);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    try { localStorage.setItem(KEY, next); } catch { /* no storage */ }
  }, []);
  const value = useMemo<I18nValue>(() => ({
    lang, setLang, locale: lang === "kn" ? "kn-IN" : "en-IN", pick: (text) => text[lang],
    t: (key, params) => {
      let text: string = strings[key][lang === "en" ? 0 : 1];
      for (const [name, value] of Object.entries(params ?? {})) text = text.replaceAll(`{${name}}`, String(value));
      return text;
    },
  }), [lang, setLang]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (!value) throw new Error("useI18n needs I18nProvider");
  return value;
}
