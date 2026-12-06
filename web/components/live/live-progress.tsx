"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiUnavailable } from "@/components/api-unavailable";
import { useI18n } from "@/components/i18n-provider";
import { Button } from "@/components/ui/button";
import { ApiError, ApiUnavailableError, cancelLive, getLiveJob, startLive } from "@/lib/api";
import type { LiveErrorCode, LiveJob, StepState } from "@/lib/types";

const POLL_MS = 1000;
/** Consecutive failed polls before the API is declared unreachable. */
const MAX_FAILURES = 5;

/** m:ss, or h:mm:ss from one hour on. */
export function formatElapsed(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = String(total % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/** started_at is ISO UTC; tolerate a missing zone suffix by reading it as UTC. */
function parseStart(iso: string): number {
  return Date.parse(/(Z|[+-]\d\d:?\d\d)$/.test(iso) ? iso : `${iso}Z`);
}

/** Neutral marker per step state: empty circle, filled dot, check, dash. No motion, no status colours. */
function Marker({ state }: { state: StepState | "stopped" }) {
  const base = "inline-flex size-4 shrink-0 items-center justify-center";
  if (state === "stopped") {
    return (
      <span aria-hidden="true" className={`${base} text-sm leading-none text-muted-foreground`}>
        ■
      </span>
    );
  }
  if (state === "running") {
    return (
      <span aria-hidden="true" className={base}>
        <span className="size-2.5 rounded-full bg-foreground" />
      </span>
    );
  }
  if (state === "done") {
    return (
      <span aria-hidden="true" className={`${base} text-sm leading-none`}>
        ✓
      </span>
    );
  }
  if (state === "skipped") {
    return (
      <span aria-hidden="true" className={`${base} text-sm leading-none text-muted-foreground`}>
        –
      </span>
    );
  }
  return (
    <span aria-hidden="true" className={base}>
      <span className="size-2.5 rounded-full border border-muted-foreground" />
    </span>
  );
}

type View = { kind: "loading" } | { kind: "job"; job: LiveJob } | { kind: "untracked" } | { kind: "unavailable" };

/** Progress page body for a live analysis: polls the job once a second until it ends. */
export function LiveProgress({ jobId, busy = false }: { jobId: string; busy?: boolean }) {
  const { dict } = useI18n();
  const t = dict.live;
  const router = useRouter();
  const [view, setView] = useState<View>({ kind: "loading" });
  const [now, setNow] = useState(() => Date.now());
  const [cancelling, setCancelling] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const stopped = useRef(false);
  const timerRef = useRef<ReturnType<typeof setInterval> | undefined>(undefined);

  // The polling effect must depend on the job id only, so the router is read through a ref.
  const routerRef = useRef(router);
  useEffect(() => {
    routerRef.current = router;
  });

  const apply = useCallback((job: LiveJob) => {
    setView({ kind: "job", job });
    if (job.state === "done") routerRef.current.replace(`/analysis/${job.slug}`);
  }, []);

  useEffect(() => {
    stopped.current = false;
    let inFlight = false;
    let failures = 0;
    const finish = () => {
      stopped.current = true;
      clearInterval(timerRef.current);
    };
    const poll = async () => {
      if (inFlight || stopped.current) return;
      inFlight = true;
      try {
        const job = await getLiveJob(jobId);
        if (stopped.current) return;
        failures = 0;
        if (job === null) {
          setView({ kind: "untracked" });
          finish();
          return;
        }
        apply(job);
        setNow(Date.now());
        if (job.state !== "running") finish();
      } catch {
        if (stopped.current) return;
        failures += 1;
        if (failures >= MAX_FAILURES) {
          setView({ kind: "unavailable" });
          finish();
        }
      } finally {
        inFlight = false;
      }
    };
    timerRef.current = setInterval(() => void poll(), POLL_MS);
    void poll();
    return () => {
      stopped.current = true;
      clearInterval(timerRef.current);
    };
  }, [jobId, apply]);

  // The elapsed text moves every second while the job runs, independent of the poll result.
  const running = view.kind === "job" && view.job.state === "running";
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => setNow(Date.now()), POLL_MS);
    return () => clearInterval(id);
  }, [running]);

  async function cancel() {
    setActionError(null);
    setCancelling(true);
    try {
      const job = await cancelLive(jobId);
      if (job) {
        // A poll already in flight may still answer "running": stop polling so it is dropped.
        if (job.state !== "running") {
          stopped.current = true;
          clearInterval(timerRef.current);
        }
        apply(job);
      } else {
        stopped.current = true;
        clearInterval(timerRef.current);
        setView({ kind: "untracked" });
      }
    } catch {
      setActionError(t.cancelFailed);
    } finally {
      setCancelling(false);
    }
  }

  async function tryAgain(target: string) {
    setActionError(null);
    setRetrying(true);
    try {
      const res = await startLive(target);
      router.push("busy" in res ? `/live/${encodeURIComponent(res.busy)}?busy=1` : `/live/${encodeURIComponent(res.job_id)}`);
    } catch (err) {
      setActionError(err instanceof ApiUnavailableError ? dict.apiUnavailable.title : err instanceof ApiError && err.status === 422 ? dict.analysis.picker.invalidName : t.startFailed);
      setRetrying(false);
    }
  }

  if (view.kind === "unavailable") return <ApiUnavailable level={1} />;

  const back = (
    <Link href="/" className="inline-flex min-h-11 items-center text-sm underline underline-offset-4 sm:min-h-9">
      {t.backToTargets}
    </Link>
  );

  if (view.kind === "untracked") {
    return (
      <section aria-labelledby="live-title" className="max-w-xl space-y-3">
        <h1 id="live-title" className="text-2xl font-semibold tracking-tight">
          {t.pageTitle}
        </h1>
        <p>{t.untracked}</p>
        {back}
      </section>
    );
  }

  if (view.kind === "loading") {
    return (
      <section aria-labelledby="live-title" aria-busy="true" className="max-w-xl space-y-3">
        <h1 id="live-title" className="text-2xl font-semibold tracking-tight">
          {t.pageTitle}
        </h1>
        <p className="text-sm text-muted-foreground">{t.loading}</p>
      </section>
    );
  }

  const { job } = view;
  const elapsed = formatElapsed(now - parseStart(job.started_at));
  const errorCode: LiveErrorCode = job.error_code ?? "internal";

  return (
    <section aria-labelledby="live-title" className="max-w-xl space-y-6">
      <div className="space-y-1">
        <h1 id="live-title" className="text-3xl font-semibold tracking-tight">
          {job.target}
        </h1>
        <p className="text-sm text-muted-foreground">
          <span>{t.state[job.state]}</span>
          <span aria-hidden="true"> · </span>
          <span>{t.elapsed} </span>
          <span className="font-mono tabular-nums">{elapsed}</span>
        </p>
      </div>

      {busy && job.state === "running" && <p className="text-sm">{t.busyNotice.replace("{target}", job.target)}</p>}

      {job.state === "running" && <p className="text-sm">{t.usualDuration}</p>}

      <div aria-live="polite">
        <ol aria-label={t.stepsLabel} className="divide-y border-y">
          {job.steps.map((step) => {
            // A step still marked running after the job ended was stopped, not running.
            const shown = step.state === "running" && job.state !== "running" ? "stopped" : step.state;
            return (
              <li key={step.code} className="flex min-h-11 items-center gap-3 py-2">
                <Marker state={shown} />
                <span className={shown === "skipped" ? "flex-1 text-muted-foreground" : "flex-1"}>{t.step[step.code]}</span>
                <span className="text-sm text-muted-foreground">{t.stepState[shown]}</span>
              </li>
            );
          })}
        </ol>
      </div>

      {job.state === "running" && (
        <Button type="button" variant="outline" className="min-h-11 sm:min-h-9" disabled={cancelling} onClick={() => void cancel()}>
          {cancelling ? t.cancelling : t.cancel}
        </Button>
      )}

      {job.state === "done" && <p className="text-sm text-muted-foreground">{t.opening}</p>}

      {job.state === "failed" && (
        <div className="space-y-3">
          <p>{t.error[errorCode]}</p>
          <Button type="button" className="min-h-11 sm:min-h-9" disabled={retrying} onClick={() => void tryAgain(job.target)}>
            {t.tryAgain}
          </Button>
        </div>
      )}

      {job.state === "cancelled" && (
        <div className="space-y-2">
          <p>{t.cancelled}</p>
          {back}
        </div>
      )}

      {actionError && (
        <p role="alert" className="text-sm text-destructive">
          {actionError}
        </p>
      )}
    </section>
  );
}
