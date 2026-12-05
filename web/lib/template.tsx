import { Fragment, type ReactNode } from "react";

/** Fills {name} placeholders with strings. Unknown names become "". */
export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, k: string) => (k in values ? String(values[k]) : ""));
}

/** Fills {name} placeholders with React nodes (links, inline code), keeping each language's word order. */
export function fillNodes(template: string, slots: Record<string, ReactNode>): ReactNode[] {
  return template.split(/(\{\w+\})/).map((part, i) => {
    const key = part.match(/^\{(\w+)\}$/)?.[1];
    return <Fragment key={i}>{key && key in slots ? slots[key] : part}</Fragment>;
  });
}

/** Inline code in running text (file names, commands). */
export function Code({ children }: { children: ReactNode }) {
  return <code className="rounded-sm bg-muted px-1.5 py-0.5 font-mono text-[0.85em] text-foreground">{children}</code>;
}
