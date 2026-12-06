import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { LanguageToggle } from "@/components/language-toggle";
import { MainNav } from "@/components/main-nav";
import { ThemeToggle } from "@/components/theme-toggle";
import { getHealth } from "@/lib/api";
import { getRequestDict } from "@/lib/i18n/server";

export async function SiteHeader() {
  const [dict, health] = await Promise.all([getRequestDict(), getHealth()]);

  return (
    <header className="border-b bg-background">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 px-4 sm:h-14 sm:flex-nowrap sm:px-6">
        <Link
          href="/"
          aria-label={dict.nav.home}
          className="flex h-12 items-center text-[15px] font-semibold tracking-tight sm:h-auto"
        >
          AstrAI
        </Link>

        <MainNav />

        <div className="ml-auto flex items-center gap-2">
          {health && (health.live || health.mode === "demo") && (
            <Tooltip>
              <TooltipTrigger asChild>
                <Badge
                  variant="outline"
                  tabIndex={0}
                  className="h-6 rounded-sm px-2 font-normal text-muted-foreground"
                >
                  {health.live ? dict.common.liveMode : dict.common.recordedDemo}
                </Badge>
              </TooltipTrigger>
              <TooltipContent>{health.live ? dict.common.liveModeHint : dict.common.recordedDemoHint}</TooltipContent>
            </Tooltip>
          )}
          <LanguageToggle />
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
