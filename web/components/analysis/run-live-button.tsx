"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useI18n } from "@/components/i18n-provider";
import { Button } from "@/components/ui/button";
import { ApiError, ApiUnavailableError, startLive } from "@/lib/api";

/**
 * Starts a live analysis under the same target name and opens its progress page.
 * "Run again" on a live package, "Run live anyway" on a recorded one.
 */
export function RunLiveButton({ target, mode }: { target: string; mode: "recorded" | "live" }) {
  const { dict } = useI18n();
  const router = useRouter();
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setError(null);
    setStarting(true);
    try {
      const res = await startLive(target);
      router.push("busy" in res ? `/live/${encodeURIComponent(res.busy)}?busy=1` : `/live/${encodeURIComponent(res.job_id)}`);
    } catch (err) {
      if (err instanceof ApiUnavailableError) setError(dict.apiUnavailable.title);
      else if (err instanceof ApiError && err.status === 422) setError(dict.analysis.picker.invalidName);
      else setError(dict.analysis.picker.startFailed);
      setStarting(false);
    }
  }

  const t = dict.analysis.runLive;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <Button type="button" variant="outline" className="min-h-11 sm:min-h-9" disabled={starting} onClick={() => void run()}>
        {starting ? t.starting : mode === "live" ? t.again : t.anyway}
      </Button>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
