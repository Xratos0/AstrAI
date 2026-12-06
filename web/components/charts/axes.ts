import type uPlot from "uplot";
import type { ChartColors } from "./uplot-chart";

const LABEL_SIZE = 18;

/**
 * Live legend readout that stays empty until the cursor is on a data index, so before any hover the legend is a
 * plain key of series names (uPlot would print "--"). Also empty where this series has no point at the hovered x.
 * Decimal point is always ".", as everywhere else on the page.
 */
export function legendValue(format: (v: number) => string) {
  return (_u: uPlot, v: number | null, _seriesIdx: number, dataIdx: number | null): string =>
    dataIdx == null || v == null || !Number.isFinite(v) ? "" : format(v);
}

/** Thin axes, quiet grid, tabular figures from the mono face. */
export function axis(colors: ChartColors, label: string, side: "x" | "y"): uPlot.Axis {
  const font = `11px ${colors.font}`;
  const base: uPlot.Axis = {
    label,
    stroke: colors.axis,
    font,
    labelFont: `12px ${colors.fontSans}`,
    labelSize: LABEL_SIZE,
    grid: { stroke: colors.grid, width: 1 },
    ticks: { stroke: colors.grid, width: 1, size: 4 },
  };
  if (side === "x") return { ...base, size: 34 + LABEL_SIZE - 14 };
  return {
    ...base,
    // Fluxes sit within a few hundred ppm of 1, so the tick step decides the decimals ("0.9998", not "1").
    values: (_u, splits, _axisIdx, _foundSpace, foundIncr) => {
      const decimals = Math.min(8, Math.max(0, Math.ceil(-Math.log10(foundIncr) - 1e-9)));
      return splits.map((v) => v.toFixed(decimals));
    },
    // Width follows the longest tick label ("0.99985"), so nothing is clipped at any zoom level.
    size: (u, values, axisIdx, cycleNum) => {
      const ax = u.axes[axisIdx];
      if (cycleNum > 1) return (ax as { _size?: number })._size ?? 56;
      let size = (ax.ticks?.size ?? 4) + (ax.gap ?? 5) + LABEL_SIZE + 8;
      const longest = (values ?? []).reduce((a, v) => (v.length > a.length ? v : a), "");
      if (longest) {
        u.ctx.font = font;
        size += u.ctx.measureText(longest).width / devicePixelRatio;
      }
      return Math.ceil(size);
    },
  };
}
