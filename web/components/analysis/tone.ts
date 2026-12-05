// Tailwind classes for each tone from lib/status.ts. Colour is never the only signal:
// every badge also carries its text label, and "untested" is drawn dashed.
import type { Tone } from "@/lib/status";

export const TONE_BADGE: Record<Tone, string> = {
  pass: "border-transparent bg-pass-bg text-pass-fg",
  fail: "border-transparent bg-fail-bg text-fail-fg",
  suspect: "border-transparent bg-suspect-bg text-suspect-fg",
  untested: "border-dashed border-untested bg-transparent text-muted-foreground",
  cap: "border-transparent bg-muted text-foreground",
  known: "border-transparent bg-known-bg text-primary",
  neutral: "border-border bg-transparent text-muted-foreground",
};

export const TONE_DOT: Record<Tone, string> = {
  pass: "bg-pass",
  fail: "bg-fail",
  suspect: "bg-suspect",
  untested: "border border-dashed border-untested",
  cap: "bg-foreground/55",
  known: "bg-primary",
  neutral: "bg-muted-foreground/45",
};
