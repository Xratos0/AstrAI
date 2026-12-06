"use client";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

/** The solar symbol marks values that inherit the solar-fallback assumption (star.is_fallback). */
export function SolarMark({ label }: { label: string }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-label={label}
          className="ml-1.5 inline-flex size-6 items-center justify-center rounded-sm align-middle text-foreground outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring active:bg-accent"
        >
          <span aria-hidden="true" className="text-sm leading-none">
            ☉
          </span>
        </button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}
