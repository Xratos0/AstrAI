"use client";

import { useId, useState } from "react";
import { StatusBadge } from "@/components/analysis/status-badge";
import { useI18n } from "@/components/i18n-provider";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import {
  filterTargets,
  isDetected,
  type SplitFilter,
  type StatusFilter,
  type TargetFilters,
  type TruthFilter,
} from "@/lib/benchmark";
import { formatValue } from "@/lib/format";
import { statusTone } from "@/lib/status";
import { fill } from "@/lib/template";
import type { BenchmarkRow, BenchmarkStatusCode } from "@/lib/types";

const STATUS_ORDER: BenchmarkStatusCode[] = [
  "strong_candidate",
  "candidate",
  "fp_suspect",
  "false_positive",
  "no_signal",
  "known_planet",
  "error",
];

/** A value the pipeline did not produce: a quiet dash for the eye, the words for screen readers. */
function Missing({ label }: { label: string }) {
  return (
    <>
      <span aria-hidden="true" className="text-muted-foreground">
        –
      </span>
      <span className="sr-only">{label}</span>
    </>
  );
}

function Pair({ found, catalogue, digits, missing }: { found: number | null; catalogue: number | null; digits: number; missing: string }) {
  const f = formatValue(found, digits);
  const c = formatValue(catalogue, digits);
  return (
    <span className="font-mono whitespace-nowrap tabular-nums">
      {f ?? <Missing label={missing} />}
      <span className="text-muted-foreground"> / </span>
      {c ?? <Missing label={missing} />}
    </span>
  );
}

export function TargetsTable({ rows }: { rows: readonly BenchmarkRow[] }) {
  const { dict } = useI18n();
  const t = dict.benchmark.targets;
  const truth = dict.benchmark.truth;
  const missing = dict.common.notMeasured;
  const ids = { split: useId(), truth: useId(), status: useId(), count: useId() };
  const [filters, setFilters] = useState<TargetFilters>({ split: "all", truth: "all", status: "all" });
  const shown = filterTargets(rows, filters);
  const statuses = STATUS_ORDER.filter((s) => rows.some((r) => r.status_code === s));

  const set = <K extends keyof TargetFilters>(key: K, value: TargetFilters[K]) =>
    setFilters((f) => ({ ...f, [key]: value }));

  return (
    <div>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
        <div className="flex flex-col gap-1.5">
          <span id={ids.split} className="text-xs font-medium text-muted-foreground">
            {t.split}
          </span>
          <ToggleGroup
            type="single"
            variant="outline"
            spacing={0}
            aria-labelledby={ids.split}
            value={filters.split}
            onValueChange={(v) => v && set("split", v as SplitFilter)}
          >
            {(["all", "dev", "test"] as const).map((v) => (
              <ToggleGroupItem key={v} value={v} className="h-11 px-3 data-[state=on]:font-semibold sm:h-9">
                {t[v]}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={ids.truth} className="text-xs font-medium text-muted-foreground">
            {t.truth}
          </label>
          <Select value={filters.truth} onValueChange={(v) => set("truth", v as TruthFilter)}>
            <SelectTrigger id={ids.truth} className="min-w-52 data-[size=default]:h-11 sm:data-[size=default]:h-9">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{t.allClasses}</SelectItem>
              <SelectItem value="confirmed">{truth.confirmed}</SelectItem>
              <SelectItem value="false_positive">{truth.false_positive}</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={ids.status} className="text-xs font-medium text-muted-foreground">
            {t.status}
          </label>
          <Select value={filters.status} onValueChange={(v) => set("status", v as StatusFilter)}>
            <SelectTrigger id={ids.status} className="min-w-48 data-[size=default]:h-11 sm:data-[size=default]:h-9">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{t.allStatuses}</SelectItem>
              {statuses.map((s) => (
                <SelectItem key={s} value={s}>
                  {dict.status[s]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <p id={ids.count} aria-live="polite" className="font-mono text-xs text-muted-foreground tabular-nums sm:ml-auto sm:pb-2.5">
          {fill(t.count, { shown: shown.length, total: rows.length })}
        </p>
      </div>

      <div className="mt-4 rounded-lg border bg-card">
        <Table aria-describedby={ids.count}>
          <TableCaption className="sr-only">{t.caption}</TableCaption>
          <TableHeader>
            <TableRow>
              <TableHead>{t.cols.koi}</TableHead>
              <TableHead>{t.cols.split}</TableHead>
              <TableHead className="whitespace-normal">{t.cols.truth}</TableHead>
              <TableHead>{t.cols.status}</TableHead>
              <TableHead className="text-right whitespace-normal">{t.cols.period}</TableHead>
              <TableHead>{t.cols.match}</TableHead>
              <TableHead className="text-right whitespace-normal">{t.cols.rp}</TableHead>
              <TableHead className="text-right">{t.cols.snr}</TableHead>
              <TableHead>{t.cols.centroid}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {shown.length === 0 ? (
              <TableRow>
                <TableCell colSpan={9} className="py-8 text-center text-muted-foreground">
                  {t.empty}
                </TableCell>
              </TableRow>
            ) : (
              shown.map((r) => {
                const detected = isDetected(r);
                return (
                  <TableRow key={`${r.split}-${r.kepid}`}>
                    <TableCell className="font-mono">{r.koi ?? `KIC ${r.kepid}`}</TableCell>
                    <TableCell>{r.split === "dev" ? t.dev : t.test}</TableCell>
                    <TableCell className="whitespace-nowrap">
                      {r.truth_class ? dict.benchmark.truthShort[r.truth_class] : <Missing label={missing} />}
                    </TableCell>
                    <TableCell>
                      <StatusBadge tone={statusTone(r.status_code)}>{dict.status[r.status_code]}</StatusBadge>
                    </TableCell>
                    <TableCell className="text-right">
                      <Pair found={detected ? r.period_days : null} catalogue={r.koi_period} digits={5} missing={missing} />
                    </TableCell>
                    <TableCell>
                      {r.period_match && r.period_match !== "none" ? t.match[r.period_match] : <Missing label={missing} />}
                    </TableCell>
                    <TableCell className="text-right">
                      <Pair found={detected ? r.rp_earth : null} catalogue={r.koi_prad} digits={2} missing={missing} />
                    </TableCell>
                    <TableCell className="text-right font-mono tabular-nums">
                      {formatValue(r.snr, 1) ?? <Missing label={missing} />}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      {r.centroid_method ? t.centroid[r.centroid_method] : <Missing label={missing} />}
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
