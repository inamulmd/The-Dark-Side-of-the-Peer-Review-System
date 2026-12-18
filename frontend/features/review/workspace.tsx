import { useState, useEffect } from "react";
import { Check, FilePenLine, Sparkles, Plus, Send } from "lucide-react";
import { api, message, type Account } from "@/lib/api";
import { Citation, Evidence } from "./evidence";
import { History, Summary } from "./history";
import {
  names,
  label,
  type Passage,
  type Draft,
  type Job,
  type Suggestion,
  type Review,
} from "./types";

type Decide = (
  item: Suggestion,
  action: string,
  text?: string,
) => Promise<void>;
function Choice({ item, decide }: { item: Suggestion; decide: Decide }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(item.edited_text ?? item.feedback);
  return (
    <article className="review-idea paper-stack">
      <div className="row between">
        <span className="stage">
          {label(item.category)} · {item.severity}
        </span>
        <strong>
          {
            (
              {
                pending: "Pending",
                reject: "Rejected",
                edit: "Edited",
                accept: "Accepted",
              } as Record<string, string>
            )[item.disposition]
          }
        </strong>
      </div>
      <div>
        <h4>{item.title}</h4>
        <p>{item.description}</p>
      </div>
      <div>
        <strong>Suggested improvement</strong>
        <p>{item.improvement}</p>
      </div>
      <div>
        <p className="row">
          <Check size={15} /> Quote checked · Assess the claim yourself
        </p>
        <Citation row={item.evidence[0]} />
      </div>
      {editing ? (
        <>
          <label>
            Revised feedback
            <textarea
              value={text}
              maxLength={4000}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
          <div className="row">
            <button
              className="secondary"
              disabled={!text.trim()}
              onClick={async () => {
                await decide(item, "edit", text);
                setEditing(false);
              }}
            >
              Use my edit
            </button>
            <button className="text-button" onClick={() => setEditing(false)}>
              Cancel
            </button>
          </div>
        </>
      ) : (
        <div className="row">
          <button
            className="secondary"
            onClick={() => void decide(item, "accept")}
          >
            Accept
          </button>
          <button className="secondary" onClick={() => setEditing(true)}>
            Edit
          </button>
          <button
            className="text-button"
            onClick={() => void decide(item, "reject")}
          >
            Reject
          </button>
        </div>
      )}
    </article>
  );
}

function assistance(job: Job | null) {
  if (!job) return "";
  if (job.status === "queued" || job.status === "running")
    return "Reading passages locally. You can keep writing.";
  if (job.status === "succeeded")
    return "Suggestion ready for your assessment.";
  if (job.error_code === "withheld")
    return "Feedback withheld. The response was invalid, unsupported or overlapped earlier feedback.";
  if (job.error_code === "insufficient_evidence")
    return "Insufficient evidence for this topic. Check the PDF before drawing conclusions.";
  return "The local assistant could not complete this request. You can continue manually.";
}

function Workspace({
  initial,
  me,
  refresh,
}: {
  initial: Review;
  me: Account;
  refresh: () => void;
}) {
  const [item, setItem] = useState(initial);
  const [draft, setDraft] = useState<Draft>({
    summary: initial.summary,
    private_note: initial.private_note,
    recommendation: initial.recommendation,
    comments: initial.comments,
    scores: initial.scores,
  });
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [attest, setAttest] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [topic, setTopic] = useState("design");
  const [workflow, setWorkflow] = useState(initial.job?.workflow ?? "single");
  const [citations, setCitations] = useState<Record<string, Passage>>(
    initial.sources ?? {},
  );
  const path = "/reviews/" + item.id;
  const waiting = ["queued", "running"].includes(item.job?.status ?? "");
  useEffect(() => {
    if (!waiting) return;
    let live = true;
    const poll = setInterval(
      () =>
        void api<Review>(path)
          .then((data) => {
            if (!live) return;
            if (data.submitted_at) {
              setItem(data);
              return;
            }
            setItem((old) =>
              old.job?.id === data.job?.id && old.revision === data.revision
                ? { ...old, job: data.job, suggestions: data.suggestions }
                : old,
            );
            if (data.revision !== item.revision)
              setError("The saved draft changed. Reopen it before continuing.");
          })
          .catch((e) => {
            if (live) setError(message(e));
          }),
      3000,
    );
    return () => {
      live = false;
      clearInterval(poll);
    };
  }, [waiting, path, item.revision]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  function change(patch: Partial<Draft>) {
    setDraft((old) => ({ ...old, ...patch }));
    setDirty(true);
    setAttest(false);
    setNotice("");
  }
  function add(row?: Passage) {
    if (row) setCitations((old) => ({ ...old, [row.chunk_id]: row }));
    change({
      comments: [
        ...draft.comments,
        {
          body: "",
          category: "general",
          audience: "author",
          chunk_id: row?.chunk_id,
        },
      ],
    });
    requestAnimationFrame(() =>
      document
        .getElementById("observation-" + item.id + "-" + draft.comments.length)
        ?.focus(),
    );
  }
  async function mutate(
    url: string,
    method: string,
    body: object,
    action: string,
  ) {
    setError("");
    setBusy(true);
    setNotice("");
    try {
      const next = await api<Review>(url, method, body, me, item.revision);
      setItem(next);
      setAttest(false);
      if (action === "save") {
        setDirty(false);
        setNotice("Draft saved.");
      }
      if (action === "submit") refresh();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function generate() {
    setBusy(true);
    setError("");
    try {
      const job = await api<Job>(
        "/ai/manuscripts/" + item.paper + "/generate-review",
        "POST",
        { assignment_id: item.assignment_id, categories: [topic], workflow },
        me,
      );
      setItem((old) => ({ ...old, job }));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  if (item.submitted_at) return <Summary item={item} />;
  const ready =
    draft.summary.trim() &&
    draft.recommendation &&
    Object.keys(draft.scores).length === 7;
  const approved = item.suggestions.filter((x) =>
    ["edit", "accept"].includes(x.disposition),
  );
  const decide: Decide = (x, disposition, edited_text) =>
    mutate(
      "/suggestions/" + x.id,
      "PATCH",
      { disposition, edited_text },
      "decision",
    );
  return (
    <section className="review-area paper-stack" aria-label="Review workspace">
      <div className="row between">
        <h2>Review workspace</h2>
        <span className="stage">
          {dirty ? "Unsaved changes" : "Private draft · " + item.revision}
        </span>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <fieldset disabled={busy} className="review-columns">
        <div className="paper-stack review-writing">
          <h3>
            <FilePenLine size={19} /> Your review
          </h3>
          <label>
            Summary for authors
            <textarea
              rows={5}
              maxLength={12000}
              value={draft.summary}
              onChange={(e) => change({ summary: e.target.value })}
              placeholder="Summarize the contribution, strengths and main concerns."
            />
          </label>
          {draft.comments.map((note, i) => {
            function update(patch: Partial<typeof note>) {
              change({
                comments: draft.comments.map((n, j) =>
                  i === j ? { ...n, ...patch } : n,
                ),
              });
            }
            const source = note.chunk_id && citations[note.chunk_id];
            return (
              <div key={i} className="review-note paper-stack">
                <div className="row between">
                  <strong>Observation {i + 1}</strong>
                  <button
                    className="text-button"
                    onClick={() =>
                      change({
                        comments: draft.comments.filter((_, j) => j !== i),
                      })
                    }
                  >
                    Remove
                  </button>
                </div>
                {source && <Citation row={source} />}
                <label>
                  Observation text
                  <textarea
                    id={"observation-" + item.id + "-" + i}
                    maxLength={4000}
                    value={note.body}
                    onChange={(e) => update({ body: e.target.value })}
                  />
                </label>
                <label>
                  Category
                  <select
                    value={note.category}
                    onChange={(e) => update({ category: e.target.value })}
                  >
                    <option value="general">General</option>
                    {Object.keys(item.rubric).map((k) => (
                      <option value={k} key={k}>
                        {label(k)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Audience
                  <select
                    value={note.audience}
                    onChange={(e) => update({ audience: e.target.value })}
                  >
                    <option value="author">For authors</option>
                    <option value="editor">Editor only</option>
                  </select>
                </label>
              </div>
            );
          })}
          <button
            className="secondary"
            disabled={draft.comments.length >= 50}
            onClick={() => add()}
          >
            <Plus size={16} /> Add observation
          </button>
          {approved.length > 0 && (
            <div className="paper-stack reviewed">
              <strong>Approved feedback for authors</strong>
              {approved.map((s) => (
                <p key={s.id}>{s.edited_text ?? s.feedback}</p>
              ))}
            </div>
          )}
          <div>
            <h3>Assessment</h3>
            <p>Rate each criterion from 1 (weak) to 5 (excellent).</p>
          </div>
          <div className="review-scores">
            {Object.entries(names).map(([key, name]) => (
              <label key={key}>
                {name}
                <select
                  value={draft.scores[key] ?? ""}
                  onChange={(e) => {
                    const scores = { ...draft.scores };
                    if (e.target.value) scores[key] = Number(e.target.value);
                    else delete scores[key];
                    change({ scores });
                  }}
                >
                  <option value="">Unrated</option>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>
                      {n} / 5
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <label>
            Recommendation for editor
            <select
              value={draft.recommendation ?? ""}
              onChange={(e) =>
                change({ recommendation: e.target.value || null })
              }
            >
              <option value="">Select recommendation</option>
              {["accept", "minor_revision", "major_revision", "reject"].map(
                (k) => (
                  <option key={k} value={k}>
                    {label(k)}
                  </option>
                ),
              )}
            </select>
          </label>
          <label>
            Confidential note for editor
            <textarea
              maxLength={6000}
              placeholder="Optional"
              value={draft.private_note}
              onChange={(e) => change({ private_note: e.target.value })}
            />
          </label>
          <div className="row">
            <button
              className="secondary"
              disabled={!dirty || draft.comments.some((c) => !c.body.trim())}
              onClick={() => void mutate(path, "PATCH", draft, "save")}
            >
              Save draft
            </button>
            <p role="status">
              {draft.comments.some((c) => !c.body.trim())
                ? "Complete or remove empty observations."
                : notice}
            </p>
          </div>
          <div className="review-final paper-stack">
            <h3>Submit to editor</h3>
            <p>
              Submission locks your review and closes PDF access. Only accepted
              or edited suggestions will be included.
            </p>
            {!ready && (
              <p>Complete your summary, seven ratings and recommendation.</p>
            )}
            {dirty && <p>Save changes before submitting.</p>}
            <label className="choice">
              <input
                type="checkbox"
                checked={attest}
                disabled={dirty || !ready}
                onChange={(e) => setAttest(e.target.checked)}
              />
              I checked the evidence and take responsibility for this review and
              all included feedback.
            </label>
            <button
              className="primary compact"
              disabled={dirty || !ready || !attest}
              onClick={() =>
                void mutate(path + "/submit", "POST", { attest }, "submit")
              }
            >
              <Send size={16} /> Submit review
            </button>
          </div>
        </div>
        <aside className="paper-stack review-resources">
          <Evidence item={item} me={me} attach={add} />
          <section className="paper-stack" aria-label="Review assistant">
            <h3>
              <Sparkles size={19} /> Local review assistant
            </h3>
            {item.available ? (
              <>
                <p>
                  Optional AI feedback from this version. Verify every claim
                  against the source.
                </p>
                <label>
                  Review topic
                  <select
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                  >
                    {Object.keys(item.rubric).map((k) => (
                      <option key={k} value={k}>
                        {label(k)}
                      </option>
                    ))}
                  </select>
                </label>
                <p>{item.rubric[topic]}</p>
                <label>
                  Review method
                  <select
                    value={workflow}
                    disabled={waiting}
                    onChange={(e) =>
                      setWorkflow(e.target.value === "team" ? "team" : "single")
                    }
                  >
                    <option value="single">Single reviewer model</option>
                    <option value="team">Three-role review</option>
                  </select>
                </label>
                {workflow === "team" && (
                  <p>
                    Passage selection, topic review and a separate evidence
                    check use local resources. The same model reviews and checks
                    the claim. Verify it yourself before including it.
                  </p>
                )}
                <button
                  className="secondary"
                  disabled={waiting}
                  onClick={generate}
                >
                  Generate suggestion
                </button>
              </>
            ) : (
              <p>
                Local AI is unavailable. You can search the manuscript, write
                and submit your own review.
              </p>
            )}
            <p role="status">{assistance(item.job)}</p>
            {item.job?.steps?.length ? (
              <details>
                <summary>
                  Last run · {item.job.tokens} tokens · $0 API cost
                </summary>
                {item.job.steps.map((step) => (
                  <p key={step.role}>
                    {step.role} ·{" "}
                    {step.count !== undefined
                      ? step.count + " passages"
                      : step.tokens +
                        " tokens in " +
                        ((step.ms ?? 0) / 1000).toFixed(1) +
                        "s"}{" "}
                    {step.verdict}
                  </p>
                ))}
              </details>
            ) : null}
            {item.suggestions.map((s) => (
              <Choice key={s.id} item={s} decide={decide} />
            ))}
          </section>
        </aside>
      </fieldset>
    </section>
  );
}

export function ReviewPanel({
  id,
  me,
  refresh,
  completed,
}: {
  id: string;
  me: Account;
  refresh: () => void;
  completed: boolean;
}) {
  const [review, setReview] = useState<Review>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function start() {
    setBusy(true);
    setError("");
    try {
      setReview(
        await api<Review>("/reviews", "POST", { assignment_id: id }, me),
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  if (completed) return <History id={id} me={me} refresh={refresh} />;
  if (review) return <Workspace initial={review} me={me} refresh={refresh} />;
  return (
    <div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <button className="primary compact" disabled={busy} onClick={start}>
        Open review workspace
      </button>
    </div>
  );
}
