import { useEffect, useState } from "react";
import { api, message, type Account } from "@/lib/api";
import type { Paper, Package } from "@/features/submissions/types";

type Context = {
  choices: { key: string; label: string; body: string }[];
  panel: string;
  count: number;
  outstanding: number;
  decision: {
    package: Package;
    id: string;
    own: boolean;
    review_set: string;
  } | null;
};

export function PackageView({
  data,
  download = false,
}: {
  data: Package;
  download?: boolean;
}) {
  return (
    <article className="paper-stack">
      <h3>
        Version {data.version} · {data.outcome}
      </h3>
      <p style={{ whiteSpace: "pre-wrap" }}>{data.rationale}</p>
      {data.feedback.map((f, i) => (
        <div key={i} className="desk-decision">
          <strong>
            {f.label} · Comment {i + 1}
          </strong>
          <p style={{ whiteSpace: "pre-wrap" }}>{f.body}</p>
        </div>
      ))}
      {download && (
        <button
          className="secondary"
          onClick={() => {
            const url = URL.createObjectURL(
              new Blob(
                [
                  [
                    data.outcome,
                    data.rationale,
                    ...data.feedback.map(
                      (f, i) =>
                        f.label + " · Comment " + (i + 1) + "\n" + f.body,
                    ),
                  ].join("\n\n"),
                ],
                { type: "text/plain;charset=utf-8" },
              ),
            );
            const a = document.createElement("a");
            a.href = url;
            a.download = "decision-version-" + data.version + ".txt";
            a.click();
            setTimeout(() => URL.revokeObjectURL(url), 10000);
          }}
        >
          Download decision
        </button>
      )}
    </article>
  );
}

export function Decision({
  paper,
  me,
  reload,
}: {
  paper: Paper;
  me: Account;
  reload: () => void;
}) {
  const path = "/manuscripts/" + paper.id + "/decision";
  const [data, set] = useState<Context>();
  const [error, fail] = useState("");
  const [busy, lock] = useState(false);
  const [tick, refresh] = useState(0);
  const [outcome, choose] = useState("Minor revision");
  const d = data?.decision;
  useEffect(() => {
    let live = true;
    api<Context>(path)
      .then((value) => {
        if (live) set(value);
      })
      .catch((e) => {
        if (live) fail(message(e));
      });
    return () => {
      live = false;
    };
  }, [tick, path]);
  async function write(suffix: string, body: object) {
    lock(true);
    fail("");
    try {
      await api(path + suffix, "POST", body, me, paper.revision);
      if (suffix === "/release") {
        reload();
        return;
      }
      set(undefined);
      refresh((n) => n + 1);
    } catch (e) {
      fail(message(e));
    } finally {
      lock(false);
    }
  }
  return (
    <div className="paper-stack">
      <div className="row between">
        <strong>Decision and release</strong>
        <button
          className="text-button"
          disabled={busy}
          onClick={() => {
            fail("");
            refresh((n) => n + 1);
          }}
        >
          Refresh reviews
        </button>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {data ? (
        <>
          <p>
            {data.count} valid {data.count === 1 ? "review" : "reviews"} ·{" "}
            {data.outstanding} open{" "}
            {data.outstanding === 1
              ? "invitation or assignment"
              : "invitations or assignments"}
            .
            {data.outstanding > 0 &&
              " Resolve these before recording a decision."}{" "}
            Acceptance and rejection require two independent reviews. A revision
            requires one.
          </p>
          {d ? (
            <div className="paper-stack">
              <strong>Private decision · Review before release</strong>
              <PackageView data={d.package} />
              {d.own && d.review_set === data.panel && !data.outstanding ? (
                <form
                  className="paper-stack"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void write("/release", {
                      decision_id: d.id,
                      confirm: true,
                    });
                  }}
                >
                  <label className="choice">
                    <input type="checkbox" required />I checked the wording,
                    identities and selected comments. Release this exact package
                    to the author.
                  </label>
                  <button className="primary" disabled={busy}>
                    Release to author
                  </button>
                </form>
              ) : (
                <p role="alert">
                  The panel or handling editor changed. Cancel this decision and
                  reassess the submission.
                </p>
              )}
              <button
                className="secondary"
                disabled={busy}
                onClick={() =>
                  void write("/cancel", { decision_id: d.id, confirm: true })
                }
              >
                Cancel private decision
              </button>
            </div>
          ) : (
            <form
              className="paper-stack"
              onSubmit={(e) => {
                e.preventDefault();
                const fields = new FormData(e.currentTarget);
                void write("", {
                  outcome,
                  rationale: fields.get("rationale"),
                  selected: fields.getAll("selected"),
                  panel: data.panel,
                });
              }}
            >
              <label>
                Outcome
                <select
                  value={outcome}
                  onChange={(e) => choose(e.target.value)}
                >
                  {[
                    "Minor revision",
                    "Major revision",
                    "Accepted",
                    "Rejected",
                  ].map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <label>
                Message to the author
                <textarea
                  name="rationale"
                  required
                  minLength={3}
                  maxLength={12000}
                  rows={5}
                />
              </label>
              <div>
                <strong>Feedback to share</strong>
                <p>
                  Only checked comments will appear.{" "}
                  {paper.mode === "open"
                    ? "Open review includes reviewer names."
                    : "Check for identifying details before release."}{" "}
                  Private notes and scores are excluded.
                </p>
              </div>
              {data.choices.map((c) => (
                <label className="choice" key={c.key}>
                  <input type="checkbox" name="selected" value={c.key} />
                  <span>
                    {c.label} · {c.body}
                  </span>
                </label>
              ))}
              <button
                className="primary"
                disabled={
                  busy ||
                  !!data.outstanding ||
                  data.count < (outcome.endsWith("revision") ? 1 : 2)
                }
              >
                Record private decision
              </button>
            </form>
          )}
        </>
      ) : (
        !error && <p role="status">Loading submitted reviews…</p>
      )}
    </div>
  );
}

type Candidate = { body: string; summary: string; flagged: number[] };
type Preview = { pdf: string; digest: string; warnings: string[] };
export function BlindCopy({ paper, me }: { paper: Paper; me: Account }) {
  const path = "/editor/versions/" + paper.version_id + "/blind-copy";
  const [data, set] = useState<Candidate>();
  const [preview, show] = useState<Preview>();
  const [error, fail] = useState("");
  const [busy, lock] = useState(false);
  const [url, link] = useState("");
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  async function run(action: "prepare" | "preview" | "approve") {
    lock(true);
    fail("");
    try {
      if (action === "prepare") {
        set(await api<Candidate>(path));
        return;
      }
      const result = await api<Preview>(
        path,
        "POST",
        {
          body: data?.body,
          summary: data?.summary,
          checked: action === "approve",
          digest: preview?.digest,
        },
        me,
        paper.revision,
      );
      if (action === "approve") location.reload();
      else {
        const bytes = Uint8Array.from(atob(result.pdf), (c) => c.charCodeAt(0));
        link(
          URL.createObjectURL(new Blob([bytes], { type: "application/pdf" })),
        );
        show(result);
      }
    } catch (e) {
      fail(message(e));
    } finally {
      lock(false);
    }
  }
  return (
    <section className="panel analysis-desk paper-stack">
      <h2>Double-blind reviewer copy</h2>
      {paper.blind_ready ? (
        <p>
          Approved for this version. Invitations, reviewer access and AI
          evidence use the checked copy.
        </p>
      ) : (
        <>
          <p>
            Make a separate text-only PDF. Figures, layout and front matter are
            omitted. Verify that equations, tables and scientific meaning
            survive. Automated masking can miss identities.
          </p>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {data ? (
            <>
              <p>
                Check these original pages for names, references and
                affiliations · {data.flagged.join(", ") || "No cues detected"}
              </p>
              <label>
                Anonymous invitation summary
                <textarea
                  value={data.summary}
                  maxLength={1500}
                  onChange={(e) => {
                    set({ ...data, summary: e.target.value });
                    show(undefined);
                  }}
                />
              </label>
              <label>
                Reviewer text
                <textarea
                  rows={12}
                  value={data.body}
                  onChange={(e) => {
                    set({ ...data, body: e.target.value });
                    show(undefined);
                  }}
                />
              </label>
              <button
                disabled={busy}
                className="secondary"
                onClick={() => void run("preview")}
              >
                Generate preview
              </button>
              {preview && url && (
                <form
                  className="paper-stack"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void run("approve");
                  }}
                >
                  <a href={url} target="_blank" rel="noreferrer">
                    Inspect anonymous PDF
                  </a>
                  {preview.warnings.length > 0 && (
                    <p>Check remaining cues · {preview.warnings.join(", ")}</p>
                  )}
                  <label className="choice">
                    <input type="checkbox" required />I verified the PDF and
                    summary for identifying details and completeness. Approval
                    locks this copy.
                  </label>
                  <button className="primary" disabled={busy}>
                    Approve reviewer copy
                  </button>
                </form>
              )}
            </>
          ) : (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => void run("prepare")}
            >
              Prepare anonymous copy
            </button>
          )}
        </>
      )}
    </section>
  );
}
