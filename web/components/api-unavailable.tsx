"use client";

import { Fragment } from "react";
import { useI18n } from "@/components/i18n-provider";

const SLOTS: Record<string, string> = { command: "npm run dev", dir: "web/" };

/** Fills {command} / {dir} placeholders with inline code, keeping each language's word order. */
function fill(template: string) {
  return template.split(/(\{\w+\})/).map((part, i) => {
    const key = part.match(/^\{(\w+)\}$/)?.[1];
    return key && SLOTS[key] ? (
      <code key={i} className="rounded-sm bg-muted px-1.5 py-0.5 font-mono text-[0.85em] text-foreground">
        {SLOTS[key]}
      </code>
    ) : (
      <Fragment key={i}>{part}</Fragment>
    );
  });
}

/** Shown when the Python API cannot be reached. */
export function ApiUnavailable({ level = 2 }: { level?: 1 | 2 }) {
  const { dict } = useI18n();
  const Heading = level === 1 ? "h1" : "h2";
  return (
    <section
      role="alert"
      aria-labelledby="api-unavailable-title"
      className="max-w-xl rounded-lg border bg-card p-5 sm:p-6"
    >
      <Heading id="api-unavailable-title" className="text-base font-semibold">
        {dict.apiUnavailable.title}
      </Heading>
      <p className="mt-2 text-sm leading-relaxed">{fill(dict.apiUnavailable.body)}</p>
      <p className="mt-1 text-sm text-muted-foreground">{dict.apiUnavailable.retry}</p>
    </section>
  );
}
