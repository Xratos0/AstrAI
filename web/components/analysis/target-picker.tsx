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
import { statusTone } from "@/lib/status";
import type { DemoTarget } from "@/lib/types";
import { StatusBadge } from "./status-badge";

/** Searchable list of the recorded demo targets; choosing one opens its analysis. */
export function TargetPicker({ current, targets }: { current: string; targets: DemoTarget[] }) {
  const { dict } = useI18n();
  const t = dict.analysis;
  const router = useRouter();
  const [open, setOpen] = useState(false);
  // No route-level loading.tsx (it would turn an unknown slug's 404 into a streamed 200),
  // so the trigger itself shows that the next target is on its way.
  const [pending, startTransition] = useTransition();
  const labelId = useId();
  const buttonId = useId();
  const listId = useId();
  const selected = targets.find((x) => x.slug === current);

  if (targets.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <span id={labelId} className="text-sm text-muted-foreground">
        {t.picker.label}
      </span>
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <button
            id={buttonId}
            type="button"
            role="combobox"
            aria-expanded={open}
            aria-controls={listId}
            aria-labelledby={`${labelId} ${buttonId}`}
            aria-busy={pending || undefined}
            className="inline-flex min-h-11 items-center gap-3 rounded-md border bg-card px-3 text-sm outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring active:bg-accent sm:min-h-9"
          >
            <span className="font-medium">{selected?.target ?? current}</span>
            {pending && <span className="text-xs text-muted-foreground">{t.picker.loading}</span>}
            <span aria-hidden="true" className="text-muted-foreground">
              ▾
            </span>
          </button>
        </PopoverTrigger>
        <PopoverContent id={listId} align="start" className="w-[min(24rem,calc(100vw-2rem))] p-0">
          <Command>
            <CommandInput placeholder={t.picker.search} aria-label={t.picker.search} />
            <CommandList className="max-h-[min(24rem,60vh)]">
              <CommandEmpty>{t.picker.empty}</CommandEmpty>
              <CommandGroup>
                {targets.map((x) => (
                  <CommandItem
                    key={x.slug}
                    value={`${x.target} ${x.slug}`}
                    onSelect={() => {
                      setOpen(false);
                      if (x.slug !== current) startTransition(() => router.push(`/analysis/${x.slug}`));
                    }}
                    className="flex items-center gap-3 py-2"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block font-medium">{x.target}</span>
                      {x.role && <span className="block text-xs text-muted-foreground">{t.role[x.role]}</span>}
                    </span>
                    <span className="flex shrink-0 items-center gap-2">
                      {x.slug === current && <span className="text-xs text-muted-foreground">{t.picker.current}</span>}
                      <StatusBadge tone={statusTone(x.status_code)}>{dict.status[x.status_code]}</StatusBadge>
                    </span>
                  </CommandItem>
                ))}
              </CommandGroup>
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
    </div>
  );
}
