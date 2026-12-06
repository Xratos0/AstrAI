"use client";

import type uPlot from "uplot";
import { useMemo } from "react";
import { axis } from "@/components/charts/axes";
import { UPlotChart, type BuildOptions, type ChartColors } from "@/components/charts/uplot-chart";
import { useI18n } from "@/components/i18n-provider";
import { roundsLayout } from "@/lib/benchmark";
import type { BenchmarkRun, BenchmarkSummary, RoundMetricKey } from "@/lib/types";

const SERIES: { key: RoundMetricKey; label: "period" | "fpCaught" | "planetFalseFp"; color: keyof ChartColors; dash?: number[] }[] = [
  { key: "period_match_rate", label: "period", color: "model" },
  { key: "fp_caught_rate", label: "fpCaught", color: "emphasis" },
  { key: "planet_false_fp_rate", label: "planetFalseFp", color: "observed", dash: [5, 4] },
];

const MARKER_RADIUS = 4;

/**
 * Three rates per round: dev rounds, an empty column, then both test looks. Dev rounds 4 and 5 are drawn
 * with hollow markers (in-sample). Categorical x, so there is no zoom.
 */
export function RoundsChart({ rounds }: { rounds: BenchmarkSummary["rounds"] }) {
  const { dict } = useI18n();
  const t = dict.benchmark.rounds;
  const layout = useMemo(() => roundsLayout(rounds), [rounds]);

  const data = useMemo<uPlot.AlignedData>(
    () => [layout.x, ...SERIES.map((s) => layout.values[s.key])],
    [layout],
  );

  const build = useMemo<BuildOptions>(() => {
    const short = (run: BenchmarkRun | null) =>
      run == null
        ? ""
        : run === "test"
          ? `${t.test}\n${t.firstLook}`
          : run === "test_v2"
            ? `${t.test}\n${t.secondLook}`
            : `${t.dev}\n${run.replace("dev_", "")}`;
    const long = (run: BenchmarkRun | null) =>
      run == null ? "" : run === "test" ? t.firstLookLong : run === "test_v2" ? t.secondLookLong : `${t.dev} ${run.replace("dev_", "")}`;
    const last = layout.x.length - 1;

    return (c: ChartColors) => ({
      scales: { x: { time: false, range: [-0.5, last + 0.5] }, y: { range: [0, 1] } },
      axes: [
        {
          ...axis(c, t.round, "x"),
          size: 58,
          grid: { show: false },
          splits: () => layout.x.filter((i) => layout.runs[i] != null),
          values: (_u: uPlot, splits: number[]) => splits.map((i) => short(layout.runs[i] ?? null)),
        },
        {
          ...axis(c, t.rate, "y"),
          splits: () => [0, 0.25, 0.5, 0.75, 1],
          values: (_u: uPlot, splits: number[]) => splits.map((v) => `${Math.round(v * 100)}%`),
        },
      ],
      series: [
        // Empty before hover, so the legend starts as a plain key (no "--").
        { label: t.round, value: (_u: uPlot, v: number | null) => (v == null ? "" : long(layout.runs[v] ?? null)) },
        ...SERIES.map((s) => ({
          label: t[s.label],
          stroke: c[s.color] as string,
          width: 1.5,
          dash: s.dash,
          points: { show: false },
          value: (_u: uPlot, v: number | null) => (v == null ? "" : `${(v * 100).toFixed(1)}%`),
        })),
      ],
      cursor: { drag: { x: false, y: false, setScale: false }, points: { show: false } },
      legend: { live: true },
      hooks: {
        // Markers are drawn here because uPlot styles points per series, not per point.
        draw: [
          (u: uPlot) => {
            const ctx = u.ctx;
            const r = MARKER_RADIUS * devicePixelRatio;
            ctx.save();
            ctx.lineWidth = 1.5 * devicePixelRatio;
            SERIES.forEach((s, si) => {
              const ys = u.data[si + 1];
              const color = c[s.color] as string;
              layout.x.forEach((xv, i) => {
                const yv = ys[i];
                if (yv == null) return;
                const x = u.valToPos(xv, "x", true);
                const y = u.valToPos(yv, "y", true);
                ctx.beginPath();
                ctx.arc(x, y, r, 0, 2 * Math.PI);
                ctx.fillStyle = layout.inSample[i] ? c.background : color;
                ctx.strokeStyle = color;
                ctx.fill();
                ctx.stroke();
              });
            });
            ctx.restore();
          },
        ],
      },
    });
  }, [layout, t]);

  return (
    <UPlotChart title={t.title} description={t.description} unavailableLabel={dict.analysis.lightCurve.chartUnavailable} data={data} build={build}>
      <p className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
        <svg aria-hidden="true" width="10" height="10" viewBox="0 0 10 10" className="shrink-0">
          <circle cx="5" cy="5" r="4" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
        {t.inSampleNote}
      </p>
    </UPlotChart>
  );
}
