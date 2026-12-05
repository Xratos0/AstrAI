import type uPlot from "uplot";

type Num = number | null | undefined;

const isNum = (v: Num): v is number => typeof v === "number" && Number.isFinite(v);

/** Points with a finite x and y, sorted by x. uPlot needs ascending x. */
export function sortedPairs(x: readonly Num[], y: readonly Num[]): [number[], number[]] {
  const idx: number[] = [];
  const n = Math.min(x.length, y.length);
  for (let i = 0; i < n; i++) if (isNum(x[i]) && isNum(y[i])) idx.push(i);
  idx.sort((a, b) => (x[a] as number) - (x[b] as number));
  return [idx.map((i) => x[i] as number), idx.map((i) => y[i] as number)];
}

/**
 * Merge two (t, f) series onto one strictly increasing x axis for uPlot.
 * Series A fills the first y array and series B the second, `null` where a series has no point at that x.
 * A time shared by both series shares a column. Repeated times inside one series get their own column,
 * nudged forward by a negligible amount (about 1e-9 d), so no point is dropped.
 */
export function mergeSeries(
  tA: readonly Num[],
  fA: readonly Num[],
  tB: readonly Num[],
  fB: readonly Num[],
): uPlot.AlignedData {
  const [ax, ay] = sortedPairs(tA, fA);
  const [bx, by] = sortedPairs(tB, fB);
  const total = ax.length + bx.length;
  const xs: number[] = [];
  const ya: (number | null)[] = [];
  const yb: (number | null)[] = [];
  let origX = Number.NaN;
  let i = 0;
  let j = 0;
  while (i < ax.length || j < bx.length) {
    const takeA = j >= bx.length || (i < ax.length && ax[i] <= bx[j]);
    const x = takeA ? ax[i] : bx[j];
    const last = xs.length - 1;
    const slot = takeA ? ya : yb;
    if (last >= 0 && x === origX && slot[last] === null) {
      slot[last] = takeA ? ay[i] : by[j];
    } else {
      const prev = last >= 0 ? xs[last] : -Infinity;
      xs.push(x > prev ? x : prev + Math.max(1e-9, Math.abs(prev) * 1e-13));
      origX = x;
      ya.push(takeA ? ay[i] : null);
      yb.push(takeA ? null : by[j]);
    }
    if (takeA) i++;
    else j++;
  }
  if (xs.length > total) throw new Error("mergeSeries: more columns than points");
  return [xs, ya, yb];
}

/** Days to hours. `null` stays `null`. */
export function toHours(tDays: readonly Num[]): (number | null)[] {
  return tDays.map((d) => (isNum(d) ? d * 24 : null));
}

/**
 * Transit marks inside [min, max] (sorted input assumed), thinned so neighbours are at least `minPx` apart
 * when the window is `widthPx` wide. A cheap way to keep 1700 marks readable when zoomed out.
 */
export function thinMarks(
  times: readonly number[],
  min: number,
  max: number,
  widthPx: number,
  minPx = 3,
): number[] {
  const out: number[] = [];
  const span = max - min;
  if (!(span > 0) || !(widthPx > 0)) return out;
  const minGap = (minPx * span) / widthPx;
  let last = -Infinity;
  for (const t of times) {
    if (t < min || t > max) continue;
    if (t - last < minGap) continue;
    out.push(t);
    last = t;
  }
  return out;
}
