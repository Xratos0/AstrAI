import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { I18nProvider } from "@/components/i18n-provider";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { Lang } from "@/lib/i18n";

/** Renders inside the same providers as app/layout.tsx. */
export function renderWithI18n(ui: ReactElement, lang: Lang = "en") {
  return render(
    <I18nProvider lang={lang}>
      <TooltipProvider>{ui}</TooltipProvider>
    </I18nProvider>,
  );
}
