"use client";

import { useI18n } from "@/components/i18n-provider";
import { fileUrl } from "@/lib/api";
import type { Package } from "@/lib/types";

const link =
  "inline-flex min-h-11 items-center justify-between gap-3 rounded-md border px-3 text-sm outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring active:bg-accent sm:min-h-9";

/**
 * Recorded review note and its LaTeX source; each link only when the file exists. The pipeline writes the PDF
 * note in Turkish and the AASTeX source in English with its Turkish status and check labels left in, without the
 * figure files, so each link says which language it is in.
 */
export function Downloads({ slug, files }: { slug: string; files: Package["files"] }) {
  const { dict, lang } = useI18n();
  const t = dict.analysis.downloads;
  const items = [
    // The Turkish PDF needs no language note in the Turkish UI.
    { kind: "pdf" as const, name: files.pdf, label: t.pdf, langNote: lang === "tr" ? null : t.pdfLang },
    { kind: "tex" as const, name: files.tex, label: t.tex, langNote: t.texLang },
  ].filter((i) => i.name);
  if (items.length === 0) return null;

  return (
    <section aria-labelledby="downloads-title">
      <h2 id="downloads-title" className="text-lg font-semibold tracking-tight">
        {t.title}
      </h2>
      <ul className="mt-3 grid gap-2">
        {items.map((i) => (
          <li key={i.kind}>
            <a href={fileUrl(slug, i.kind)} download={`${slug}-${i.name}`} className={link}>
              <span className="py-2">
                <span className="block">{i.label}</span>
                {i.langNote && <span className="block text-xs text-muted-foreground">{i.langNote}</span>}
              </span>
              <span className="font-mono text-xs text-muted-foreground">.{i.kind}</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
