"use client";

import { createContext, useContext } from "react";
import { getDict, type Dict, type Lang } from "@/lib/i18n";

const I18nContext = createContext<{ lang: Lang; dict: Dict } | null>(null);

export function I18nProvider({ lang, children }: { lang: Lang; children: React.ReactNode }) {
  return <I18nContext.Provider value={{ lang, dict: getDict(lang) }}>{children}</I18nContext.Provider>;
}

/** Current language and dictionary in Client Components. */
export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside <I18nProvider>");
  return ctx;
}
