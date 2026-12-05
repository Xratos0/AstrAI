"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { useI18n } from "@/components/i18n-provider";

// Benchmark and How it works are built in the following tasks of this plan.
const ITEMS = [
  { href: "/", key: "analysis", match: ["/", "/analysis"] },
  { href: "/benchmark", key: "benchmark", match: ["/benchmark"] },
  { href: "/how-it-works", key: "howItWorks", match: ["/how-it-works"] },
] as const;

function isActive(pathname: string, match: readonly string[]) {
  return match.some((m) => (m === "/" ? pathname === "/" : pathname === m || pathname.startsWith(`${m}/`)));
}

export function MainNav() {
  const pathname = usePathname();
  const { dict } = useI18n();

  return (
    <nav
      aria-label={dict.nav.label}
      className="order-last -mx-4 w-[calc(100%+2rem)] overflow-x-auto border-t px-4 sm:order-none sm:mx-0 sm:w-auto sm:border-t-0 sm:px-0"
    >
      <ul className="flex gap-6">
        {ITEMS.map((item) => {
          const active = isActive(pathname, item.match);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  // the 2px accent underline is the one place the accent marks "where you are"
                  "flex h-11 items-center border-b-2 text-sm whitespace-nowrap transition-colors sm:h-14",
                  active
                    ? "border-primary text-foreground"
                    : "border-transparent text-muted-foreground hover:text-foreground",
                )}
              >
                {dict.nav[item.key]}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
