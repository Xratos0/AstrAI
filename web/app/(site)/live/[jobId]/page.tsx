import type { Metadata } from "next";
import { LiveProgress } from "@/components/live/live-progress";
import { getRequestDict } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getRequestDict();
  return { title: dict.live.pageTitle };
}

export default async function LivePage({ params, searchParams }: PageProps<"/live/[jobId]">) {
  const { jobId } = await params;
  const { busy } = await searchParams;
  // key: a new job id (Try again, Run again) starts from a clean polling state.
  return <LiveProgress key={jobId} jobId={jobId} busy={busy === "1"} />;
}
