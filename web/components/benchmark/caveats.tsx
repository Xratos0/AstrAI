"use client";

import { useId } from "react";
import { useI18n } from "@/components/i18n-provider";
import { Code, fillNodes } from "@/lib/template";

/** Plain-sentence limits of the benchmark, shown right under the headline numbers. */
export function Caveats() {
  const { dict } = useI18n();
  const t = dict.benchmark.caveats;
  const headingId = useId();
  const items = [t.testReused, t.inSample, t.solar, t.neverConfirms];

  return (
    <section aria-labelledby={headingId} className="rounded-lg border bg-muted/40 p-4 sm:p-5">
      <h2 id={headingId} className="text-base font-semibold">
        {t.title}
      </h2>
      <ul className="mt-3 max-w-[75ch] list-disc space-y-2 pl-5 text-sm leading-relaxed marker:text-muted-foreground">
        {items.map((text) => (
          <li key={text}>{text}</li>
        ))}
      </ul>
      <p className="mt-3 text-sm text-muted-foreground">
        {fillNodes(t.details, { file: <Code>docs/benchmark-writeup.md</Code> })}
      </p>
    </section>
  );
}
