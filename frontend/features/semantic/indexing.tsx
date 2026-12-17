import { useEffect, useState } from "react";
import { CheckCircle2, LoaderCircle, ScanSearch } from "lucide-react";
import { api, message } from "@/lib/api";
import { stamp } from "@/features/submissions/types";

export type IndexJob<T> = {
  id: string;
  status: string;
  error_code: string | null;
  model: string;
  model_revision: string;
  dimensions: number;
  finished_at: string;
  report: T | null;
  fingerprint: string;
  pipeline: string;
};
export function useRecord<T extends { job: { status: string } | null }>(
  path: string,
) {
  const [result, setResult] = useState<T>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const value = await api<T>(path);
        if (!live) return;
        setResult(value);
        setBusy(false);
        if (value.job && ["running", "queued"].includes(value.job.status))
          timer = setTimeout(load, 2000);
      } catch (e) {
        if (live) {
          setResult(undefined);
          setError(message(e));
          setBusy(false);
        }
      }
    }
    void load();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [path, refresh]);
  async function update(task: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await task();
      setRefresh((n) => n + 1);
    } catch (e) {
      setBusy(false);
      setError(message(e));
    }
  }
  return { result, error, busy, update };
}
const failures: Record<string, string> = {
  model_unavailable:
    "The model files are missing or incompatible. Verify the local encoder installation.",
  insufficient_text: "There is too little searchable text. Check the source.",
  source_changed: "The document or model changed. Build the index again.",
  index_timeout: "The index job timed out. Try a smaller input.",
};

export function IndexControl({
  job,
  disabled,
  onStart,
}: {
  job: IndexJob<unknown> | null;
  disabled: boolean;
  onStart: () => void;
}) {
  if (job?.status === "succeeded")
    return (
      <div className="model-note">
        <div className="row">
          <CheckCircle2 size={17} />
          Indexed locally · {job.dimensions} dimensions
        </div>
        <details>
          <summary>Model and run details</summary>
          <p>
            {job.model} · {stamp(job.finished_at)}
          </p>
          <p>Model revision</p>
          <code>{job.model_revision}</code>
          <p>Encoder fingerprint</p>
          <code>{job.fingerprint}</code>
          <p>Processing settings</p>
          <code>{job.pipeline}</code>
        </details>
      </div>
    );
  if (job && ["running", "queued"].includes(job.status))
    return (
      <p role="status" className="row">
        <LoaderCircle size={16} />
        Local indexing · {job.status}
      </p>
    );
  return (
    <>
      {job?.status === "failed" && (
        <p role="alert" className="error">
          {failures[job.error_code ?? ""] ??
            "Indexing failed. Check access and retry."}
        </p>
      )}
      <button className="primary compact" disabled={disabled} onClick={onStart}>
        <ScanSearch size={17} />
        {job ? "Retry indexing" : "Build search index"}
      </button>
    </>
  );
}
