"use client";

import "uplot/dist/uPlot.min.css";
import type uPlot from "uplot";
import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";

/** Chart colours read from the CSS variables of the active theme (canvas cannot use `var()`). */
export interface ChartColors {
  /** Observed points. */
  observed: string;
  /** Model curve (the accent). */
  model: string;
  /** Transit marks. */
  marks: string;
  /** Points that need to stand out from `observed`. */
  emphasis: string;
  axis: string;
  grid: string;
  /** Panel background, for hollow markers drawn on the canvas. */
  background: string;
  /** Mono face for tick numbers, sans for labels (canvas needs real family names). */
  font: string;
  fontSans: string;
}

export type BuildOptions = (colors: ChartColors) => Omit<uPlot.Options, "width" | "height">;

const FALLBACK_FONT = "ui-monospace, monospace";

function readColors(host: HTMLElement): ChartColors {
  const css = getComputedStyle(host);
  const get = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
  return {
    observed: get("--chart-1", "#545b65"),
    model: get("--chart-2", "#1b4f90"),
    marks: get("--chart-3", "#6688b6"),
    emphasis: get("--chart-5", "#161d29"),
    axis: get("--muted-foreground", "#545b65"),
    grid: get("--border", "#e2e4e8"),
    background: get("--card", "#ffffff"),
    font: get("--font-mono", FALLBACK_FONT),
    fontSans: get("--font-sans", "system-ui, sans-serif"),
  };
}

/** Plot height from the available width: shorter on phones, where the page is already long. */
function plotHeight(width: number): number {
  return width < 560 ? 220 : 280;
}

interface Props {
  title: string;
  /** Short qualifier shown next to the title, e.g. "binned in phase". */
  note?: string;
  /** What is plotted and how to operate it; shown and used as the accessible description. */
  description: string;
  /** Omit for charts without zoom (categorical x): no Reset zoom button is drawn. */
  resetLabel?: string;
  unavailableLabel: string;
  data: uPlot.AlignedData;
  /** Must be memoised: the chart is rebuilt when it changes. */
  build: BuildOptions;
  /** Notes under the plot, e.g. a key for marker styles the uPlot legend cannot show. */
  children?: React.ReactNode;
}

/**
 * A uPlot chart with a heading, a text description, a reset-zoom button and a ResizeObserver.
 * uPlot is imported on the client only. The chart is rebuilt (keeping the zoom) when the theme changes.
 */
export function UPlotChart({ title, note, description, resetLabel, unavailableLabel, data, build, children }: Props) {
  const titleId = useId();
  const descId = useId();
  const hostRef = useRef<HTMLDivElement>(null);
  const plotRef = useRef<uPlot | null>(null);
  const zoomRef = useRef<{ data: uPlot.AlignedData; min: number; max: number } | null>(null);
  const [themeKey, setThemeKey] = useState(0);
  const [failed, setFailed] = useState(false);

  // next-themes toggles a class on <html>; watching it also catches the first paint of the stored theme.
  useEffect(() => {
    const observer = new MutationObserver(() => setThemeKey((k) => k + 1));
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;
    let cancelled = false;
    let observer: ResizeObserver | undefined;
    let plot: uPlot | undefined;

    // Tick widths are measured on the canvas, so wait for the webfonts or the y axis gets too narrow.
    Promise.all([import("uplot"), document.fonts?.ready])
      .then(([{ default: UPlot }]) => {
        if (cancelled) return;
        const width = host.clientWidth || 600;
        const options = build(readColors(host));
        const zoom = zoomRef.current; // the init pass of setScale below clears it
        plot = new UPlot(
          {
            ...options,
            width,
            height: plotHeight(width),
            hooks: {
              ...options.hooks,
              setScale: [
                ...(options.hooks?.setScale ?? []),
                (u, key) => {
                  if (key !== "x") return;
                  const xs = u.data[0];
                  const { min, max } = u.scales.x;
                  const full = min === xs[0] && max === xs[xs.length - 1];
                  zoomRef.current = full || min == null || max == null ? null : { data, min, max };
                },
              ],
            },
          },
          data,
          host,
        );
        plotRef.current = plot;
        if (zoom && zoom.data === data) plot.setScale("x", { min: zoom.min, max: zoom.max });

        let lastWidth = width;
        observer = new ResizeObserver(([entry]) => {
          const w = Math.floor(entry.contentRect.width);
          if (!plot || w <= 0 || w === lastWidth) return;
          lastWidth = w;
          plot.setSize({ width: w, height: plotHeight(w) });
        });
        observer.observe(host);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });

    return () => {
      cancelled = true;
      observer?.disconnect();
      plot?.destroy();
      plotRef.current = null;
    };
  }, [data, build, themeKey]);

  function reset() {
    const xs = data[0];
    zoomRef.current = null;
    if (xs.length) plotRef.current?.setScale("x", { min: xs[0], max: xs[xs.length - 1] });
  }

  return (
    <figure className="rounded-lg border bg-card p-3 sm:p-4">
      <div className="flex items-start justify-between gap-3">
        <h3 id={titleId} className="text-sm font-semibold">
          {title}
          {note && <span className="font-normal text-muted-foreground"> ({note})</span>}
        </h3>
        {resetLabel && (
          <Button type="button" variant="outline" size="sm" onClick={reset} className="h-11 shrink-0 sm:h-8">
            {resetLabel}
          </Button>
        )}
      </div>
      <p id={descId} className="mt-1 max-w-prose text-xs text-muted-foreground">
        {description}
      </p>
      <div
        ref={hostRef}
        role="img"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="mt-3 min-h-[220px] w-full select-none"
      />
      {failed && <p className="text-sm text-muted-foreground">{unavailableLabel}</p>}
      {children}
    </figure>
  );
}
