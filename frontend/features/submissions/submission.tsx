import Link from "next/link";
import { BlindCopy, PackageView } from "@/features/editorial/decision";
import { AnalysisDesk, Rounds } from "@/features/analysis/desk";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Clock3,
  ExternalLink,
  FileCheck2,
  LockKeyhole,
  UploadCloud,
} from "lucide-react";
import {
  api,
  ApiError,
  message,
  type Account,
  type Domain,
  type List,
} from "@/lib/api";
import {
  documentUrl,
  stamp,
  type Paper,
  type History,
  type Version,
  type Evidence,
} from "./types";
import { DraftForm, MetadataView } from "./metadata";
import { EvidenceView } from "./evidence";
import { Analysis } from "@/features/semantic/analysis";

const failures: Record<string, string> = {
  no_text:
    "No readable text was found. A scan needs a searchable PDF. No text was inferred.",
  invalid_pdf: "The PDF is damaged or invalid. Export a fresh copy.",
  encrypted_pdf: "Remove password protection before uploading.",
  interactive_pdf:
    "Remove forms, attachments and interactive actions before uploading.",
  page_limit: "Choose a PDF with 1 to 50 pages.",
  content_limit: "This PDF exceeds the parser’s content limits.",
  size_limit: "Choose a PDF up to 20 MiB.",
  parser_unavailable:
    "The local PDF parser is unavailable. Check Docker and try again.",
  timeout: "The document check timed out. Retry or simplify the file.",
  checksum_mismatch: "The stored file failed the integrity check.",
};

type Bundle = {
  paper: Paper;
  events: History[];
  versions: Version[];
  result?: Evidence;
};
const active = (p: Paper) =>
  !!p.job && ["running", "queued"].includes(p.job.status);

async function load(path: string): Promise<Bundle> {
  const paper = await api<Paper>(path);
  const [events, versions, result] = await Promise.all([
    api<List<History>>(path + "/timeline"),
    api<List<Version>>(path + "/versions"),
    paper.state === "Extracted" && paper.job?.status === "succeeded"
      ? api<Evidence>("/ai/jobs/" + paper.job.id + "/result")
      : undefined,
  ]);
  return { paper, events: events.items, versions: versions.items, result };
}

export default function Submission({
  id,
  me,
  domains,
}: {
  id: string;
  me: Account;
  domains: Domain[];
}) {
  const path = "/manuscripts/" + id;
  const [data, setData] = useState<Bundle>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [reload, setReload] = useState(0);
  const [confirm, setConfirm] = useState<"submit" | "withdraw" | null>(null);
  const [mode, setMode] = useState("single_blind");
  const author = me.active_role === "author";
  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const next = await load(path);
        if (!live) return;
        setData(next);
        setBusy(false);
        if (active(next.paper)) timer = setTimeout(refresh, 2000);
      } catch (e) {
        if (!live) return;
        if (e instanceof ApiError && [401, 403, 404].includes(e.status))
          setData(undefined);
        setError(message(e));
        setBusy(false);
      }
    }
    void refresh();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [path, reload]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const p = data?.paper;
  async function mutate(url: string, body: unknown, method = "POST") {
    if (!p || busy) return;
    setBusy(true);
    setError("");
    try {
      await api(url, method, body, me, p.revision);
      setConfirm(null);
      if (method === "PATCH") setDirty(false);
      setReload((n) => n + 1);
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }
  const warning = error && (
    <div role="alert" className="error">
      {error}{" "}
      <button
        type="button"
        className="text-button"
        onClick={() => location.reload()}
      >
        Reload
      </button>
    </div>
  );
  if (!data || !p) return warning || <p role="status">Opening manuscript…</p>;
  const draft = p.state === "Draft";
  const waiting = active(p);
  const locked = busy || waiting;
  const problem = p.job?.status === "failed" && (draft || p.state === "Failed");
  const file = documentUrl(p.version_id);
  return (
    <div className="submissions">
      <Link className="row return-link" href="/manuscripts">
        <ArrowLeft size={15} />
        All manuscripts
      </Link>
      <div className="intro">
        <div className="row">
          <span className="stage">
            {p.state === "RevisionRequested" ? "Revision requested" : p.state}
          </span>
          <p>
            Version {p.number} ·{" "}
            {p.submitted_at
              ? "Submitted " + stamp(p.submitted_at)
              : "Updated " + stamp(p.updated_at)}
          </p>
        </div>
        <h1>{p.metadata.title || "Untitled manuscript"}</h1>
      </div>
      {warning}
      {!author && p.state === "Extracted" && p.mode === "double_blind" && (
        <BlindCopy paper={p} me={me} />
      )}
      {data.versions.map(
        (v) =>
          v.released && (
            <section
              key={"release-" + v.id}
              className="panel analysis-desk paper-stack"
            >
              <h2>Released decision</h2>
              <PackageView data={v.released} download />
              {!author &&
                p.version_id === v.id &&
                ["Accepted", "Rejected"].includes(p.state) && (
                  <details>
                    <summary>Archive completed manuscript</summary>
                    <p>
                      The original and released decision will remain available
                      in history.
                    </p>
                    <button
                      className="secondary"
                      disabled={busy}
                      onClick={() => void mutate(path + "/archive", {})}
                    >
                      Confirm archive
                    </button>
                  </details>
                )}
            </section>
          ),
      )}
      {!author && p.state === "Extracted" && (
        <AnalysisDesk
          key={"desk-" + p.revision}
          paper={p}
          versions={data.versions}
          me={me}
          busy={busy}
          mutate={mutate}
        />
      )}
      {(p.number > 1 || p.state === "RevisionRequested") && (
        <Rounds
          key={"rounds-" + p.revision}
          paper={p}
          versions={data.versions}
          author={author}
          busy={locked || dirty}
          mutate={mutate}
        />
      )}
      <div className="submission-layout">
        <div className="paper-stack">
          {draft ? (
            <DraftForm
              key={p.revision}
              disabled={locked}
              domains={domains}
              data={p.metadata}
              dirty={dirty}
              onChange={() => setDirty(true)}
              onSave={(metadata) => void mutate(path, metadata, "PATCH")}
            />
          ) : (
            <MetadataView data={p.metadata} domains={domains} />
          )}
          {data.result && !author && (
            <Analysis
              key={"analysis-" + p.revision}
              paper={p}
              extraction={data.result.id}
              me={me}
            />
          )}
          {data.result && (
            <EvidenceView
              key={p.revision}
              version={p.version_id}
              result={data.result}
              author={author}
              disabled={busy}
              onCorrect={(form) =>
                void mutate(
                  "/versions/" + p.version_id + "/corrections",
                  Object.fromEntries(form),
                )
              }
            />
          )}
        </div>
        <div className="paper-stack">
          <section className="panel paper-stack">
            <h2 className="row">
              <LockKeyhole size={18} />
              Private document
            </h2>
            {p.document_id && (
              <div className="paper-stack">
                <div className="row verified">
                  <FileCheck2 size={21} />
                  <strong>
                    PDF validated · {p.pages} {p.pages === 1 ? "page" : "pages"}
                  </strong>
                </div>
                <a
                  className="secondary"
                  href={file}
                  target="_blank"
                  rel="noreferrer"
                >
                  Open PDF <ExternalLink size={15} />
                </a>
                <details>
                  <summary>SHA-256 checksum</summary>
                  <code>{p.sha256}</code>
                </details>
              </div>
            )}
            {waiting && (
              <p className="quality" role="status">
                {p.job?.kind === "validate"
                  ? "Checking PDF"
                  : "Extracting text"}{" "}
                · {p.job?.status}
                {p.job?.attempts ? " · Attempt " + p.job.attempts : ""}
              </p>
            )}
            {problem && (
              <div className="error" role="alert">
                {failures[p.job?.error_code ?? ""] ??
                  "Processing failed. Please retry."}
                {draft &&
                  p.document_id &&
                  " Your previous validated PDF is still selected."}
              </div>
            )}
            {draft && (
              <>
                <form
                  className="paper-stack"
                  onSubmit={(event) => {
                    event.preventDefault();
                    const form = new FormData(event.currentTarget);
                    const file = form.get("file");
                    if (file instanceof File && file.size > 20 * 1024 * 1024) {
                      setError("Select a PDF up to 20 MiB.");
                      return;
                    }
                    form.set("version_id", p.version_id);
                    void mutate(path + "/upload", form);
                    event.currentTarget.reset();
                  }}
                >
                  <label>
                    {p.document_id ? "Replace PDF" : "Choose PDF"}
                    <input
                      type="file"
                      name="file"
                      required
                      accept=".pdf,application/pdf"
                      disabled={locked || dirty}
                    />
                  </label>
                  <p>
                    Up to 20 MiB and 50 pages. Use a searchable PDF without a
                    password.
                  </p>
                  <button disabled={locked || dirty} className="secondary">
                    <UploadCloud size={17} />
                    Upload PDF
                  </button>
                </form>
                {dirty && (
                  <p>Save your draft before uploading or submitting.</p>
                )}
                {confirm !== "submit" && (
                  <button
                    className="primary"
                    disabled={locked || dirty || !p.document_id}
                    onClick={() => setConfirm("submit")}
                  >
                    Submit manuscript
                  </button>
                )}
              </>
            )}
            {confirm === "submit" && (
              <div className="paper-stack quality">
                <strong>Submit version {p.number}?</strong>
                <p>
                  The details and the selected PDF will be locked. Confirm you
                  have permission from all authors.
                </p>
                <button
                  className="primary"
                  disabled={locked || dirty}
                  onClick={() =>
                    void mutate(path + "/submit", { version_id: p.version_id })
                  }
                >
                  Confirm submission
                </button>
                <button
                  className="text-button"
                  onClick={() => setConfirm(null)}
                >
                  Cancel
                </button>
              </div>
            )}
            {p.state === "Submitted" && author && (
              <p>Your submission is locked and awaiting editorial screening.</p>
            )}
            {!author && p.state === "Submitted" && (
              <>
                <label>
                  Review mode
                  <select
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                  >
                    <option value="single_blind">Single-blind</option>
                    <option value="double_blind">Double-blind</option>
                    <option value="open">Open review</option>
                  </select>
                </label>
                <p>
                  Check for conflicts before handling this paper. Double-blind
                  review requires a separate anonymized copy before reviewer
                  access.
                </p>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() =>
                    void mutate("/editor/screen", { manuscript_id: id, mode })
                  }
                >
                  Start screening
                </button>
              </>
            )}
            {p.mode && (
              <p>
                {p.mode === "single_blind"
                  ? "Single-blind"
                  : p.mode === "open"
                    ? "Open"
                    : "Double-blind"}{" "}
                review
              </p>
            )}
            {!author && ["Screening", "Failed"].includes(p.state) && (
              <form
                className="paper-stack"
                onSubmit={(e) => {
                  e.preventDefault();
                  void mutate("/ai" + path + "/extract", {
                    document_id: p.document_id,
                    version_id: p.version_id,
                  });
                }}
              >
                <label className="choice">
                  <input type="checkbox" required />I checked the format and
                  permission to process this document.
                </label>
                <button className="primary" disabled={busy}>
                  {p.state === "Failed" ? "Retry extraction" : "Extract text"}
                </button>
              </form>
            )}
          </section>
          {author && data.versions.some((v) => v.uploads?.length) && (
            <details className="panel">
              <summary>Validated uploads</summary>
              {data.versions.map((v) =>
                v.uploads?.map((u) => (
                  <div className="upload-link" key={u.id}>
                    <a
                      href={documentUrl(v.id) + "?upload_number=" + u.number}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Version {v.number} · Upload {u.number}{" "}
                      {v.id === p.version_id && u.number === p.upload_number
                        ? "(selected)"
                        : ""}
                    </a>
                    <p>
                      {u.pages} {u.pages === 1 ? "page" : "pages"} ·{" "}
                      {stamp(u.created_at)}
                    </p>
                  </div>
                )),
              )}
            </details>
          )}
          <section className="panel paper-stack">
            <h2 className="row">
              <Clock3 size={18} />
              History
            </h2>
            <ol className="paper-events">
              {data.events.map((e) => (
                <li key={e.id}>
                  <strong>{e.kind.replaceAll("_", " ")}</strong>
                  <p>
                    {stamp(e.created_at)} ·{" "}
                    {e.role === "pdf_worker" ? "system" : e.role}
                  </p>
                </li>
              ))}
            </ol>
          </section>
          {author &&
            !["Withdrawn", "Accepted", "Rejected", "Archived"].includes(
              p.state,
            ) && (
              <div className="panel paper-stack">
                {confirm === "withdraw" ? (
                  <>
                    <strong>Withdraw this manuscript?</strong>
                    <p>
                      This permanently closes the submission and revokes
                      editorial access. Your history will remain available.
                    </p>
                    <button
                      className="secondary withdraw"
                      disabled={busy}
                      onClick={() =>
                        void mutate(path + "/withdraw", { confirm: true })
                      }
                    >
                      Confirm withdrawal
                    </button>
                    <button
                      className="text-button"
                      onClick={() => setConfirm(null)}
                    >
                      Cancel
                    </button>
                  </>
                ) : (
                  <button
                    className="text-button withdraw"
                    disabled={busy || dirty}
                    onClick={() => setConfirm("withdraw")}
                  >
                    Withdraw manuscript
                  </button>
                )}
              </div>
            )}
        </div>
      </div>
    </div>
  );
}
