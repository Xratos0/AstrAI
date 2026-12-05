import { formatWithError } from "@/lib/format";
import type { ErrPair } from "@/lib/types";

const MINUS = "\u2212";

/**
 * Uncertainty in the notation of the papers: "± x" when symmetric, otherwise +upper over
 * −lower stacked after the value. Renders nothing when there is no uncertainty to show.
 */
export function Uncertainty({ err, digits }: { err: ErrPair | null; digits: number }) {
  const f = formatWithError(0, err, digits);
  if (!f || (f.minus === null && f.plus === null)) return null;
  if (f.minus !== null && f.minus === f.plus) {
    return <span className="whitespace-nowrap">± {f.plus}</span>;
  }
  return (
    <span className="inline-flex flex-col align-middle text-[0.72em] leading-[1.15]">
      {f.plus !== null && <span>+{f.plus}</span>}
      {f.minus !== null && (
        <span>
          {MINUS}
          {f.minus}
        </span>
      )}
    </span>
  );
}

export function hasUncertainty(err: ErrPair | null): boolean {
  return !!err && (err[0] !== null || err[1] !== null);
}
