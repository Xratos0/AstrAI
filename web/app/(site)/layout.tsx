import { SiteHeader } from "@/components/site-header";
import { getRequestDict } from "@/lib/i18n/server";

export default async function SiteLayout({ children }: LayoutProps<"/">) {
  const dict = await getRequestDict();
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2 focus:text-sm"
      >
        {dict.common.skipToContent}
      </a>
      <SiteHeader />
      <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 sm:py-10">
        {children}
      </main>
    </>
  );
}
