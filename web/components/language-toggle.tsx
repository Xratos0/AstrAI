"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { cn } from "@/lib/utils";
import { LANG_COOKIE, LANGS, type Lang } from "@/lib/i18n";
import { useI18n } from "@/components/i18n-provider";

const ONE_YEAR = 60 * 60 * 24 * 365;

/** Stores the choice for the server (which renders every page in that language). */
function persistLang(next: Lang) {
  document.cookie = `${LANG_COOKIE}=${next}; path=/; max-age=${ONE_YEAR}; samesite=lax`;
  document.documentElement.lang = next;
}

export function LanguageToggle() {
  const { lang, dict } = useI18n();
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function choose(next: Lang) {
    if (next === lang) return;
    persistLang(next);
    startTransition(() => router.refresh());
  }

  return (
    <div role="group" aria-label={dict.settings.language} className="flex rounded-md border p-0.5">
      {LANGS.map((code) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-label={dict.lang[code]}
          aria-pressed={code === lang}
          disabled={pending}
          onClick={() => choose(code)}
          className={cn(
            "h-10 min-w-10 rounded-sm px-2 font-mono text-xs uppercase outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring sm:h-7 sm:min-w-8",
            code === lang
              ? "bg-foreground font-medium text-background"
              : "text-muted-foreground hover:bg-muted hover:text-foreground active:bg-accent",
            "disabled:opacity-60",
          )}
        >
          {code}
        </button>
      ))}
    </div>
  );
}
