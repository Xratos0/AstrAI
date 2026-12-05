// Request-scoped language for Server Components (reads the `lang` cookie).
import { cookies } from "next/headers";
import { getDict, LANG_COOKIE, parseLang, type Dict, type Lang } from "./index";

export async function getRequestLang(): Promise<Lang> {
  return parseLang((await cookies()).get(LANG_COOKIE)?.value);
}

export async function getRequestDict(): Promise<Dict> {
  return getDict(await getRequestLang());
}
