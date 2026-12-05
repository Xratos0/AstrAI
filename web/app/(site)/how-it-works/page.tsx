import type { Metadata } from "next";
import Link from "next/link";
import { PipelineDiagram, PipelineSteps } from "@/components/pipeline-diagram";
import { getRequestDict } from "@/lib/i18n/server";
import { Code, fillNodes } from "@/lib/template";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getRequestDict();
  return { title: dict.howItWorks.title };
}

/** Static page: no API call, so it also works when the Python API is down. */
export default async function HowItWorksPage() {
  const dict = await getRequestDict();
  const h = dict.howItWorks;
  return (
    <div className="space-y-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">{h.title}</h1>
        <p className="mt-2 max-w-[75ch] text-sm leading-relaxed text-muted-foreground sm:text-base">{h.lede}</p>
      </header>

      <PipelineDiagram dict={dict} />

      <section aria-labelledby="pipeline-steps">
        <h2 id="pipeline-steps" className="text-lg font-semibold tracking-tight">
          {h.stepsTitle}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">{h.keplerNote}</p>
        <div className="mt-4">
          <PipelineSteps dict={dict} />
        </div>
      </section>

      <p className="max-w-[75ch] text-sm leading-relaxed">
        {fillNodes(h.more, {
          benchmark: (
            <Link href="/benchmark" className="text-primary underline underline-offset-4 hover:no-underline">
              {h.benchmarkLink}
            </Link>
          ),
          file: <Code>docs/benchmark-writeup.md</Code>,
        })}
      </p>
    </div>
  );
}
