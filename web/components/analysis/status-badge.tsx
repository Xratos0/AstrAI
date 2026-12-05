import { cn } from "@/lib/utils";
import type { Tone } from "@/lib/status";
import { TONE_BADGE, TONE_DOT } from "./tone";

/** Rectangular status label with a tone dot. Sizes: "lg" for the verdict, "sm" for rows and lists. */
export function StatusBadge({
  tone,
  children,
  size = "sm",
  className,
}: {
  tone: Tone;
  children: React.ReactNode;
  size?: "sm" | "lg";
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex w-fit shrink-0 items-center gap-1.5 rounded-sm border font-medium whitespace-nowrap",
        size === "lg" ? "h-8 px-2.5 text-sm" : "h-6 px-2 text-xs",
        TONE_BADGE[tone],
        className,
      )}
    >
      <span aria-hidden="true" className={cn("rounded-full", size === "lg" ? "size-2" : "size-1.5", TONE_DOT[tone])} />
      {children}
    </span>
  );
}
