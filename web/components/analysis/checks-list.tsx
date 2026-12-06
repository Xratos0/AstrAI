"use client";

import { useI18n } from "@/components/i18n-provider";
import { CHECK_COPY, SECONDARY_NOTE } from "@/lib/check-copy";
import { fixed, formatCheckLimit, formatCheckValue, secondaryNote } from "@/lib/check-format";
import { checkTone } from "@/lib/status";
import type { Check, Package } from "@/lib/types";
import { checkName, determiningCheck, failureRole } from "@/lib/verdict";
import { cn } from "@/lib/utils";
import { StatusBadge } from "./status-badge";

/** Every vetting check as one row: outcome, why it matters, measured value against its limit, effect. */
export function ChecksList({ pkg }: { pkg: Package }) {
  const { dict, lang } = useI18n();
  const t = dict.check;
  const checks = pkg.verdict.checks;
  const status = pkg.verdict.status_code;
  const decisive = status === "known_planet"
    ? checks.find((c) => c.code === "known_match" && c.result === "pass")
    : determiningCheck(checks);

  function resultLabel(c: Check) {
    if (c.code === "known_match") {
      if (c.result === "pass") return t.matched;
      if (c.result === "not_applicable") return t.noMatch;
    }
    return t.result[c.result];
  }

  function effectLabel(c: Check): string | null {
    if (c.effect === "info") return null;
    const actual = c.result === "fail" || c.result === "untested";
    if (actual && failureRole(c, status) === "overridden") {
      return status === "known_planet" ? t.effect.overriddenKnown : t.effect.overridden;
    }
    return t.effect[actual ? c.effect : (`${c.effect}Would` as const)];
  }

  function measured(c: Check): { label: string; text: string | null; muted?: boolean } {
    const label = c.code === "known_match" ? t.catalogPeriod : t.measured;
    if (c.result === "untested") return { label, text: dict.common.notTested, muted: true };
    const text = formatCheckValue(c);
    const z = pkg.centroid.z;
    if (c.code === "centroid" && text && pkg.centroid.method === "difference_image" && typeof z === "number") {
      return { label, text: `${text}, ${fixed(z, 1)}σ` };
    }
    return { label, text };
  }

  function qualifier(c: Check): string | null {
    const note = secondaryNote(c);
    if (!note) return null;
    const copy = SECONDARY_NOTE[lang];
    return note.kind === "noDip" ? copy.noDip : copy.shallow.replace("{pct}", note.pct);
  }

  return (
    <section aria-labelledby="checks-title">
      <h2 id="checks-title" className="text-lg font-semibold tracking-tight">
        {dict.analysis.checks.title}
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted-foreground">{dict.analysis.checks.intro}</p>

      <ul className="mt-4 divide-y border-y">
        {checks.map((c) => {
          const id = `check-${c.code}`;
          const m = measured(c);
          const limit = formatCheckLimit(c, {
            outside: t.outside,
            secondary: t.secondaryLimit,
            centroid: t.centroidLimit,
          }, pkg.centroid.method);
          const effect = effectLabel(c);
          const note = qualifier(c);
          const isDecisive = decisive === c;
          return (
            <li
              key={c.code}
              aria-labelledby={id}
              className={cn(
                "grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[6.5rem_minmax(0,1fr)] lg:grid-cols-[6.5rem_minmax(0,1fr)_12rem]",
                isDecisive && "bg-muted/60 px-3 sm:-mx-3",
              )}
            >
              <div className="pt-0.5">
                <StatusBadge tone={checkTone(c)}>{resultLabel(c)}</StatusBadge>
              </div>

              <div className="min-w-0">
                <h3 id={id} className="text-[15px] font-medium">
                  {checkName(c, lang, pkg.centroid.method)}
                </h3>
                <p className="mt-0.5 max-w-prose text-sm leading-relaxed text-muted-foreground">
                  {CHECK_COPY[c.code][lang].why}
                </p>
                {note && <p className="mt-1.5 text-sm text-foreground">{note}</p>}
                {(effect || isDecisive) && (
                  <p className="mt-1.5 text-xs text-muted-foreground">
                    {isDecisive && <span className="font-medium text-foreground">{t.determines}</span>}
                    {isDecisive && effect && <span aria-hidden="true"> · </span>}
                    {effect}
                  </p>
                )}
              </div>

              {(m.text || limit) && (
                <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-sm sm:col-start-2 lg:col-start-auto lg:block lg:text-right">
                  {m.text && (
                    <div className="contents lg:block">
                      <dt className="text-muted-foreground lg:sr-only">{m.label}</dt>
                      <dd
                        className={cn(
                          "tabular-nums",
                          m.muted ? "text-muted-foreground" : "font-mono font-medium text-foreground lg:text-base",
                        )}
                      >
                        {m.text}
                      </dd>
                    </div>
                  )}
                  {limit && (
                    <div className="contents lg:mt-1 lg:block">
                      <dt className="text-muted-foreground lg:text-xs">
                        {c.code === "known_match" ? t.tolerance : t.limit}
                      </dt>
                      <dd className={cn("font-mono text-muted-foreground tabular-nums", c.code !== "secondary" && "whitespace-nowrap")}>
                        {limit}
                      </dd>
                    </div>
                  )}
                </dl>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
