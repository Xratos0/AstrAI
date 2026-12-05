import { en, type Dict } from "./en";
import { tr } from "./tr";

export type { Dict };
export type Lang = "en" | "tr";

export const LANGS: readonly Lang[] = ["en", "tr"];
export const DEFAULT_LANG: Lang = "en";
/** Cookie that stores the chosen UI language (set by the header toggle). */
export const LANG_COOKIE = "lang";

const DICTS: Record<Lang, Dict> = { en, tr };

export function parseLang(value: string | null | undefined): Lang {
  return value === "tr" || value === "en" ? value : DEFAULT_LANG;
}

export function getDict(lang: Lang): Dict {
  return DICTS[lang];
}
