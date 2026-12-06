"use client";

import { useRouter } from "next/navigation";
import { useId, useState, useTransition } from "react";
import { useI18n } from "@/components/i18n-provider";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { ApiError, ApiUnavailableError, startLive } from "@/lib/api";
import { fill } from "@/lib/template";
import { liveSlug, normalizeTargetName } from "@/lib/target-names";
import { statusTone } from "@/lib/status";
import type { DemoTarget } from "@/lib/types";
import { StatusBadge } from "./status-badge";

/**
 * Searchable list of the recorded and live targets; choosing one opens its analysis. A name that
 * matches nothing can be analyzed live: the last item starts a job and opens /live/{job_id}.
 */
export function TargetPicker({ current, targets }: { current: string; targets: DemoTarget[] }) {
  const { dict } = useI18n();
  const t = dict.analysis;
  const router = useRouter();
  const [open, setOpen] = useState(false);
  // No route-level loading.tsx (it would turn an unknown slug's 404 into a streamed 200),
  // so the trigger itself shows that the next target is on its way.
  const [pending, startTransition] = useTransition();
  const [query, setQuery] = useState("");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const labelId = useId();
  const buttonId = useId();
  const listId = useId();
  const selected = targets.find((x) => x.slug === current);

  const name = query.trim();
  const slugOfName = name ? liveSlug(name) : "";
  const normalized = normalizeTargetName(name).toLowerCase();
  const matches = (x: DemoTarget) =>
    name !== "" &&
    (x.source === "live"
      ? x.slug === slugOfName
      : normalizeTargetName(x.target).toLowerCase() === normalized || x.slug === name.toLowerCase());
  const byMatch = (a: DemoTarget, b: DemoTarget) => Number(matches(b)) - Number(matches(a));
  const recorded = targets.filter((x) => x.source !== "live").sort(byMatch);
  const live = targets.filter((x) => x.source === "live").sort(byMatch);
  const alreadyThere = targets.some(matches);

  async function runLive() {
    setOpen(false);
    setError(null);
    setStarting(true);
    try {
      const res = await startLive(name);
      const href = "busy" in res ? `/live/${encodeURIComponent(res.busy)}?busy=1` : `/live/${encodeURIComponent(res.job_id)}`;
      setQuery("");
      startTransition(() => router.push(href));
    } catch (err) {
      if (err instanceof ApiUnavailableError) setError(dict.apiUnavailable.title);
      else if (err instanceof ApiError && err.status === 422) setError(t.picker.invalidName);
      else setError(t.picker.startFailed);
    } finally {
      setStarting(false);
    }
  }

  const busy = pending || starting;

  function pick(x: DemoTarget) {
    setOpen(false);
    setQuery("");
    if (x.slug !== current) startTransition(() => router.push(`/analysis/${x.slug}`));
  }

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span id={labelId} className="text-sm text-muted-foreground">
        {t.picker.label}
      </span>
      <Popover
        open={open}
        onOpenChange={(next) => {
          setOpen(next);
          if (next) setError(null);
        }}
      >
        <PopoverTrigger asChild>
          <button
            id={buttonId}
            type="button"
            role="combobox"
            aria-expanded={open}
            aria-controls={listId}
            aria-labelledby={`${labelId} ${buttonId}`}
            aria-busy={busy || undefined}
            disabled={starting}
            className="inline-flex min-h-11 items-center gap-3 rounded-md border bg-card px-3 text-sm outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring active:bg-accent sm:min-h-9"
          >
            <span className="font-medium">{selected?.target ?? current}</span>
            {busy && (
              <span className="text-xs text-muted-foreground">{starting ? t.picker.starting : t.picker.loading}</span>
            )}
            <span aria-hidden="true" className="text-muted-foreground">
              ▾
            </span>
          </button>
        </PopoverTrigger>
        <PopoverContent id={listId} align="start" className="w-[min(24rem,calc(100vw-2rem))] p-0">
          <Command>
            <CommandInput
              placeholder={t.picker.search}
              aria-label={t.picker.search}
              value={query}
              onValueChange={setQuery}
            />
            <CommandList className="max-h-[min(24rem,60vh)]">
              {!name && <CommandEmpty>{t.picker.empty}</CommandEmpty>}
              <CommandGroup heading={live.length > 0 ? t.picker.recordedGroup : undefined}>
                {recorded.map((x) => (
                  <TargetItem key={x.slug} x={x} current={current} onPick={pick} />
                ))}
              </CommandGroup>
              {live.length > 0 && (
                <CommandGroup heading={t.picker.liveGroup}>
                  {live.map((x) => (
                    <TargetItem key={x.slug} x={x} current={current} onPick={pick} />
                  ))}
                </CommandGroup>
              )}
              {name && (
                <CommandGroup forceMount>
                  <CommandItem
                    forceMount
                    value="__analyze_live__"
                    onSelect={() => void runLive()}
                    className="py-2"
                  >
                    {fill(alreadyThere ? t.picker.analyzeLiveAnyway : t.picker.analyzeLive, { name })}
                  </CommandItem>
                </CommandGroup>
              )}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
      {error && (
        <p role="alert" className="basis-full text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}

function TargetItem({ x, current, onPick }: { x: DemoTarget; current: string; onPick: (x: DemoTarget) => void }) {
  const { dict } = useI18n();
  const t = dict.analysis;
  return (
    <CommandItem value={`${x.target} ${x.slug}`} onSelect={() => onPick(x)} className="flex items-center gap-3 py-2">
      <span className="min-w-0 flex-1">
        <span className="block font-medium">{x.target}</span>
        {x.role && <span className="block text-xs text-muted-foreground">{t.role[x.role]}</span>}
      </span>
      <span className="flex shrink-0 items-center gap-2">
        {x.slug === current && <span className="text-xs text-muted-foreground">{t.picker.current}</span>}
        {x.source === "live" && (
          <span className="inline-flex h-6 items-center rounded-sm border px-2 text-xs font-medium text-muted-foreground">
            {t.picker.liveTag}
          </span>
        )}
        <StatusBadge tone={statusTone(x.status_code)}>{dict.status[x.status_code]}</StatusBadge>
      </span>
    </CommandItem>
  );
}
