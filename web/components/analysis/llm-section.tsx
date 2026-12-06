"use client";

import { useState } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkMath from "remark-math";
import { useI18n } from "@/components/i18n-provider";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import type { Llm } from "@/lib/types";
import { cn } from "@/lib/utils";

/**
 * Emoji and their joiners / variation selectors, plus one following space so "## 🧭 TITLE"
 * becomes "## TITLE". Arrows (U+2190 to U+21FF) are Extended_Pictographic too but carry
 * meaning in scientific prose, so they stay.
 */
const EMOJI = /(?:(?![←-⇿])\p{Extended_Pictographic}|︎|️|‍)+[ \t]?/gu;

export function stripEmoji(text: string): string {
  return text.replace(EMOJI, "");
}

// remark-math only parses $…$ / $$…$$ so TeX is not read as emphasis; with no KaTeX the formulas
// stay verbatim TeX inside the code mapping below.
const REMARK_PLUGINS = [remarkMath];

// Page outline: h1 target, h2 sections. The model's own headings start at h3.
const heading = "mt-5 font-semibold tracking-tight first:mt-0";
const COMPONENTS: Components = {
  h1: ({ children }) => <h3 className={cn(heading, "text-base")}>{children}</h3>,
  h2: ({ children }) => <h3 className={cn(heading, "text-base")}>{children}</h3>,
  h3: ({ children }) => <h4 className={cn(heading, "text-[15px]")}>{children}</h4>,
  h4: ({ children }) => <h5 className={cn(heading, "text-sm")}>{children}</h5>,
  h5: ({ children }) => <h5 className={cn(heading, "text-sm")}>{children}</h5>,
  h6: ({ children }) => <h5 className={cn(heading, "text-sm")}>{children}</h5>,
  p: ({ children }) => <p className="mt-2 leading-relaxed">{children}</p>,
  ul: ({ children }) => <ul className="mt-2 list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="mt-2 list-decimal space-y-1 pl-5">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  hr: () => <hr className="my-5 border-border" />,
  blockquote: ({ children }) => <blockquote className="mt-2 border-l-2 pl-3 text-muted-foreground">{children}</blockquote>,
  code: ({ children }) => <code className="rounded-sm bg-muted px-1 py-0.5 font-mono text-[0.85em]">{children}</code>,
  pre: ({ children }) => <pre className="mt-2 overflow-x-auto rounded-md bg-muted p-3 text-xs">{children}</pre>,
  a: ({ href, children }) => (
    <a href={href} rel="noreferrer" className="text-primary underline underline-offset-2">
      {children}
    </a>
  ),
};

/**
 * The Gemini text, collapsed by default. The note under the heading stays visible while collapsed: the text is
 * unreviewed, may contradict the checks and cannot change the status.
 */
export function LlmSection({ llm }: { llm: Llm | null }) {
  const { dict, lang } = useI18n();
  const [open, setOpen] = useState(false);
  if (!llm) return null;
  const t = dict.analysis.llm;
  const textLang = llm.lang === "en" || llm.lang === "tr" ? llm.lang : null;

  return (
    <section aria-labelledby="llm-title" className="border-t pt-6">
      <Collapsible open={open} onOpenChange={setOpen}>
        <h2 id="llm-title" className="text-lg font-semibold tracking-tight">
          <CollapsibleTrigger aria-describedby="llm-note" className="group -mx-2 inline-flex min-h-11 items-center gap-2 rounded-md px-2 text-left outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring active:bg-accent sm:min-h-9">
            <span
              aria-hidden="true"
              className="inline-block w-3 font-mono text-muted-foreground transition-transform group-data-[state=open]:rotate-90"
            >
              ›
            </span>
            {t.title}
          </CollapsibleTrigger>
          {textLang && textLang !== lang && (
            <span className="ml-2 inline-flex h-5 items-center rounded-sm border px-1.5 align-middle text-xs font-normal text-muted-foreground">
              {t.lang[textLang]}
            </span>
          )}
        </h2>
        <p id="llm-note" className="mt-1 max-w-prose text-sm text-muted-foreground">
          {t.note}
        </p>
        <CollapsibleContent>
          <div lang={llm.lang} className="mt-4 max-w-[70ch] text-sm">
            <Markdown components={COMPONENTS} remarkPlugins={REMARK_PLUGINS} skipHtml>
              {stripEmoji(llm.text)}
            </Markdown>
          </div>
        </CollapsibleContent>
      </Collapsible>
    </section>
  );
}
