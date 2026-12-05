import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";
import { I18nProvider } from "@/components/i18n-provider";
import { ThemeProvider } from "@/components/theme-provider";
import { TooltipProvider } from "@/components/ui/tooltip";
import { getRequestDict, getRequestLang } from "@/lib/i18n/server";
import "./globals.css";

// IBM Plex: drawn for engineering documentation, full Turkish coverage, tabular figures.
// Sans for text, Mono for measured numbers and check codes.
const plexSans = IBM_Plex_Sans({
  subsets: ["latin", "latin-ext"],
  variable: "--font-plex-sans",
  display: "swap",
});

const plexMono = IBM_Plex_Mono({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500"],
  variable: "--font-plex-mono",
  display: "swap",
});

// Title and description follow the UI language (lang cookie). Pages set only their own part:
// the analysis page gives "Kepler-10", which becomes "Kepler-10 · AstrAI".
export async function generateMetadata(): Promise<Metadata> {
  const dict = await getRequestDict();
  return {
    title: { default: "AstrAI", template: "%s · AstrAI" },
    description: dict.meta.description,
  };
}

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const lang = await getRequestLang();
  return (
    <html
      lang={lang}
      className={`${plexSans.variable} ${plexMono.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="flex min-h-full flex-col">
        <ThemeProvider>
          <I18nProvider lang={lang}>
            <TooltipProvider>{children}</TooltipProvider>
          </I18nProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
