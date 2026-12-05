"use client";

import { useId } from "react";
import { useI18n } from "@/components/i18n-provider";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatPct, formatSignedPct } from "@/lib/format";
import { fill } from "@/lib/template";
import type { BenchmarkStatusCode, BenchmarkSummary, FpType, TruthClass } from "@/lib/types";

const FP_TYPES: FpType[] = ["ss", "co", "nt", "ec"];
const REL_ERR = ["depth", "rp_rs", "rp_earth", "duration"] as const;
const STATUS_ORDER: BenchmarkStatusCode[] = [
  "strong_candidate",
  "candidate",
  "fp_suspect",
  "false_positive",
  "no_signal",
  "known_planet",
  "error",
];
const TRUTHS: TruthClass[] = ["confirmed", "false_positive"];

function Panel({
  title,
  note,
  className = "",
  children,
}: {
  title: string;
  note?: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={`flex min-w-0 flex-col rounded-lg border bg-card p-4 ${className}`}>
      <h3 className="text-sm font-semibold">{title}</h3>
      {note && <p className="mt-1 text-xs text-muted-foreground">{note}</p>}
      <div className="mt-3">{children}</div>
    </div>
  );
}

/** Catch rate by KOI flag, fit accuracy against the catalogue, and the full status count. Test, second look. */
export function Breakdown({ headline }: { headline: BenchmarkSummary["headline"] }) {
  const { dict } = useI18n();
  const t = dict.benchmark.breakdown;
  const nm = dict.common.notMeasured;
  const headingId = useId();
  const confusionId = useId();
  const matched = Math.max(0, ...REL_ERR.map((k) => headline.rel_err[k]?.n ?? 0));
  const counts = (truth: TruthClass, s: BenchmarkStatusCode) => headline.confusion[truth]?.[s] ?? 0;
  const statuses = STATUS_ORDER.filter((s) => TRUTHS.some((tc) => counts(tc, s) > 0));

  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId} className="text-lg font-semibold tracking-tight">
        {t.title}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">{t.intro}</p>
      <div className="mt-4 grid items-start gap-4 md:grid-cols-2">
        <Panel title={t.fpTypes.title} note={t.fpTypes.note}>
          <Table aria-label={t.fpTypes.title}>
            <TableHeader>
              <TableRow>
                <TableHead>{t.fpTypes.flag}</TableHead>
                <TableHead className="text-right">{t.fpTypes.caught}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {FP_TYPES.map((k) => (
                <TableRow key={k}>
                  <TableCell className="whitespace-normal">{t.fpTypes[k]}</TableCell>
                  <TableCell className="text-right font-mono tabular-nums">
                    {formatPct(headline.fp_caught_by_type[k]) ?? nm}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Panel>

        <Panel title={t.confusion.title} className="md:row-span-2">
          <Table aria-labelledby={confusionId}>
            <caption id={confusionId} className="sr-only">
              {t.confusion.title}
            </caption>
            <TableHeader>
              <TableRow>
                <td />
                <TableHead colSpan={2} className="text-center">
                  {dict.benchmark.targets.cols.truth}
                </TableHead>
              </TableRow>
              <TableRow>
                <TableHead>{t.confusion.status}</TableHead>
                {TRUTHS.map((tc) => (
                  <TableHead key={tc} className="text-right">
                    {dict.benchmark.truthShort[tc]}
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {statuses.map((s) => (
                <TableRow key={s}>
                  <TableCell>{dict.status[s]}</TableCell>
                  {TRUTHS.map((tc) => (
                    <TableCell key={tc} className="text-right font-mono tabular-nums">
                      {counts(tc, s)}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
              <TableRow className="font-medium">
                <TableCell>{t.confusion.total}</TableCell>
                {TRUTHS.map((tc) => (
                  <TableCell key={tc} className="text-right font-mono tabular-nums">
                    {statuses.reduce((a, s) => a + counts(tc, s), 0)}
                  </TableCell>
                ))}
              </TableRow>
            </TableBody>
          </Table>
        </Panel>
        <Panel title={t.relErr.title} note={fill(t.relErr.note, { n: matched })}>
          <Table aria-label={t.relErr.title}>
            <TableHeader>
              <TableRow>
                <TableHead>{t.relErr.quantity}</TableHead>
                <TableHead className="text-right">{t.relErr.median}</TableHead>
                <TableHead className="text-right">{t.relErr.range}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {REL_ERR.map((k) => {
                const e = headline.rel_err[k];
                const lo = formatSignedPct(e?.p16);
                const hi = formatSignedPct(e?.p84);
                return (
                  <TableRow key={k}>
                    <TableCell className="whitespace-normal">{t.relErr[k]}</TableCell>
                    <TableCell className="text-right font-mono tabular-nums">{formatSignedPct(e?.median) ?? nm}</TableCell>
                    <TableCell className="text-right font-mono whitespace-nowrap tabular-nums">
                      {lo && hi ? fill(t.relErr.rangeValue, { lo, hi }) : nm}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </Panel>

      </div>
    </section>
  );
}
