import { notFound } from "next/navigation";
import { ApiUnavailable } from "@/components/api-unavailable";
import { ApiUnavailableError, getPackage } from "@/lib/api";
import type { Package } from "@/lib/types";

// Minimal stub so the build exercises the API client. Task 8 replaces this page.
export default async function AnalysisPage({ params }: PageProps<"/analysis/[slug]">) {
  const { slug } = await params;
  let pkg: Package | null;
  try {
    pkg = await getPackage(slug);
  } catch (err) {
    if (err instanceof ApiUnavailableError) return <ApiUnavailable level={1} />;
    throw err;
  }
  if (!pkg) notFound();
  return <h1 className="text-2xl font-semibold tracking-tight">{pkg.meta.target}</h1>;
}
