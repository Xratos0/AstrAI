import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";
import { AnalysisView } from "@/components/analysis/analysis-view";
import { ApiUnavailable } from "@/components/api-unavailable";
import { ApiUnavailableError, getPackage, getTargets } from "@/lib/api";
import type { DemoTarget, Package } from "@/lib/types";

// One fetch per request, shared by generateMetadata and the page.
const loadPackage = cache((slug: string) => getPackage(slug));

export async function generateMetadata({ params }: PageProps<"/analysis/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  try {
    const pkg = await loadPackage(slug);
    if (pkg) return { title: pkg.meta.target };
  } catch {
    // The page itself renders ApiUnavailable or the error; the title falls back to the default.
  }
  return {};
}

export default async function AnalysisPage({ params }: PageProps<"/analysis/[slug]">) {
  const { slug } = await params;
  let pkg: Package | null;
  let targets: DemoTarget[];
  try {
    [pkg, targets] = await Promise.all([loadPackage(slug), getTargets()]);
  } catch (err) {
    if (err instanceof ApiUnavailableError) return <ApiUnavailable level={1} />;
    throw err;
  }
  if (!pkg) notFound();
  return <AnalysisView pkg={pkg} targets={targets} />;
}
