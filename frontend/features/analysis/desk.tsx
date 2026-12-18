import { useEffect, useState, type FormEvent } from "react";
import {
  ChartNoAxesColumn,
  ClipboardCheck,
  GitCompareArrows,
  Mail,
} from "lucide-react";
import { api, message, type Account } from "@/lib/api";
import {
  documentUrl,
  type Paper,
  type Version,
} from "@/features/submissions/types";
import { label } from "@/features/review/types";
import { Decision } from "@/features/editorial/decision";

type Props = {
  paper: Paper;
  versions: Version[];
  busy: boolean;
  mutate: (url: string, body: unknown, method?: string) => Promise<void>;
};
type Decision = { status: string; reason: string } | null;
type Passage = {
  section: string;
  page: number;
  quote: string;
  similarity?: number;
};
type Pair = {
  before: Passage | null;
  after: Passage | null;
  similarity: number | null;
};
type Report = {
  profile: string;
  percent: number | null;
  applicable: number;
  earned: number;
  items: {
    key: string;
    status: string;
    suggested: string;
    evidence: Passage | null;
    reason: string;
    decision: Decision;
  }[];
};
type Scores = {
  count: number;
  key: string;
  attention: boolean;
  concordance: number | null;
  decision: Decision;
  reviewers: { summary: string; recommendation: string }[];
  criteria: {
    key: string;
    scores: number[];
    mean: number;
    median: number;
    sd: number | null;
    spread: number;
    attention: boolean;
  }[];
  pairs: {
    left: number;
    right: number;
    opposed: boolean;
    contrasts: [string, string][];
    gaps: string[];
    similarity: number | null;
  }[];
};
type Diff = {
  changes: Pair[];
  concerns: (Pair & {
    key: string;
    reviewer: number;
    text: string;
    suggested: string;
    reason: string;
    decision: Decision;
  })[];
  clipped: boolean;
  sampled: boolean;
  semantic_limit: number;
  semantic: boolean;
  limit: number;
  before_count: number;
  after_count: number;
};
type Save = (
  kind: string,
  item: string,
  status: string,
  reason: string,
) => Promise<void>;
const fields = (e: FormEvent<HTMLFormElement>) => {
  e.preventDefault();
  return new FormData(e.currentTarget);
};
const statuses = [
  "Present",
  "Partially Present",
  "Missing",
  "Insufficient Evidence",
  "Not Applicable",
];
function Judgment({
  save,
  kind,
  item,
  decision,
  options,
  initial,
}: {
  save?: Save;
  kind: string;
  item: string;
  decision: Decision;
  options: string[];
  initial: string;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <>
      {decision && (
        <p className="desk-decision">
          <strong>Editor · {decision.status}</strong> {decision.reason}
        </p>
      )}
      {save && (
        <details>
          <summary>
            {decision ? "Update assessment" : "Record assessment"}
          </summary>
          <form
            className="paper-stack"
            onSubmit={async (e) => {
              const f = fields(e);
              setBusy(true);
              setError("");
              try {
                await save(
                  kind,
                  item,
                  String(f.get("status")),
                  String(f.get("reason")),
                );
              } catch (err) {
                setError(message(err));
              } finally {
                setBusy(false);
              }
            }}
          >
            <label>
              Editor assessment
              <select name="status" defaultValue={decision?.status ?? initial}>
                {options.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <label>
              Reason for this assessment
              <textarea
                required
                minLength={3}
                maxLength={12000}
                name="reason"
                defaultValue={decision?.reason}
              />
            </label>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button disabled={busy} className="secondary">
              Save assessment
            </button>
          </form>
        </details>
      )}
    </>
  );
}

function Quote({ p, id }: { p: Passage | null; id: string }) {
  if (!p) return <p>No matching passage</p>;
  return (
    <blockquote>
      <a
        target="_blank"
        rel="noreferrer"
        href={documentUrl(id) + "#page=" + p.page}
      >
        {p.section} · p. {p.page}
      </a>
      {p.similarity != null && " · cosine " + p.similarity}
      <div>{p.quote}</div>
    </blockquote>
  );
}

function Checklist({
  data,
  id,
  save,
}: {
  data: Report;
  id: string;
  save?: Save;
}) {
  return (
    <div className="paper-stack">
      <div className="desk-metric">
        <strong>{data.percent === null ? "N/A" : data.percent + "%"}</strong>
        <div>
          <h3>Reporting completeness</h3>
          <p>
            {data.earned} of {data.applicable} applicable{" "}
            {data.applicable === 1 ? "point" : "points"} · Partial items earn ½
            point.
          </p>
        </div>
      </div>
      <p>
        English text cues estimate what the paper reports. No experiment was
        reproduced. Check uncertain items against the PDF. Editor assessments
        take precedence across study profiles.
      </p>
      <div>
        {data.items.map((i) => (
          <details key={i.key} className="desk-row">
            <summary>
              <span>{label(i.key)}</span>
              <span className="desk-status" data-value={i.status}>
                {i.status}
              </span>
            </summary>
            <div className="paper-stack">
              <p>
                Suggested · {i.suggested}. {i.reason}
              </p>
              {i.evidence && <Quote p={i.evidence} id={id} />}
              <Judgment
                save={save}
                decision={i.decision}
                kind="reporting"
                item={i.key}
                options={statuses}
                initial={i.status}
              />
            </div>
          </details>
        ))}
      </div>
    </div>
  );
}

function Spread({ data, save }: { data: Scores; save?: Save }) {
  if (data.count < 2)
    return (
      <p role="status">
        {data.count} valid review{data.count === 1 ? "" : "s"} submitted. Two
        independent reviews are needed to compare scores.{" "}
        {save && <a href="#invite-reviewer">Check eligible reviewers</a>}
      </p>
    );
  return (
    <div className="paper-stack">
      <div className="desk-metric">
        <strong>{data.count}</strong>
        <div>
          <h3>Independent reviews</h3>
          <p>
            {data.attention
              ? "Inspect the score gaps or opposing recommendations."
              : "No large score gaps or opposing recommendations."}{" "}
            Differences alone do not show bias.
          </p>
        </div>
      </div>
      <p>
        Scores range from 1 to 5. A gap of 2 or more highlights a criterion. SD
        is the sample standard deviation.
      </p>
      <div className="desk-table" tabIndex={0}>
        <table>
          <caption>Score heatmap and distribution</caption>
          <thead>
            <tr>
              <th>Criterion</th>
              {data.reviewers.map((_, i) => (
                <th key={i}>R{i + 1}</th>
              ))}
              <th>Mean</th>
              <th>Median</th>
              <th>SD</th>
              <th>Gap</th>
            </tr>
          </thead>
          <tbody>
            {data.criteria.map((c) => (
              <tr key={c.key}>
                <th>{label(c.key)}</th>
                {c.scores.map((n, i) => (
                  <td key={i}>
                    <span
                      style={{
                        background:
                          "color-mix(in srgb, var(--accent) " +
                          n * 13 +
                          "%, var(--paper))",
                        color: n >= 4 ? "white" : "var(--ink)",
                      }}
                    >
                      {n}
                    </span>
                  </td>
                ))}
                <td>{c.mean}</td>
                <td>{c.median}</td>
                <td>{c.sd}</td>
                <td className={c.attention ? "gap-flag" : ""}>
                  {c.spread}
                  {c.attention ? " !" : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        {data.concordance === null
          ? "Rank agreement unavailable because a reviewer used the same score throughout."
          : "Kendall’s W = " +
            data.concordance +
            " · Agreement on criterion ordering, from 0 to 1."}
      </p>
      <div>
        {data.reviewers.map((r, i) => (
          <details key={i} className="desk-row">
            <summary>
              R{i + 1} · {label(r.recommendation)}
            </summary>
            <p>{r.summary}</p>
          </details>
        ))}
      </div>
      <details>
        <summary>Compare feedback</summary>
        <p>
          Cosine compares the opening text of up to ten summaries. Similar
          wording can express different judgments.
        </p>
        {data.pairs.map((p) => (
          <p key={p.left + "-" + p.right}>
            R{p.left} / R{p.right} ·{" "}
            {p.opposed && <strong>Opposite recommendations · </strong>}Cosine{" "}
            {p.similarity ?? "unavailable"} ·{" "}
            {p.gaps.map(label).join(", ") || "No large gaps"}
            {p.contrasts.map(([a, b]) => (
              <span className="block" key={a}>
                Check possible disagreement · “{a}” / “{b}”
              </span>
            ))}
          </p>
        ))}
      </details>
      <Judgment
        save={save}
        decision={data.decision}
        kind="disagreement"
        item={data.key}
        initial="Undecided"
        options={["Undecided", "Seek another review", "No further review"]}
      />
      {save && (
        <a href="#invite-reviewer">
          Check conflicts and invite another reviewer
        </a>
      )}
    </div>
  );
}

function Comparison({
  data,
  v,
  previous,
  save,
}: {
  data: Diff;
  v: Version;
  previous: Version;
  save?: Save;
}) {
  function pair(row: Pair) {
    return (
      <div className="desk-pair">
        <div>
          <strong>Version {previous.number}</strong>
          <Quote id={previous.id} p={row.before} />
        </div>
        <div>
          <strong>Version {v.number}</strong>
          <Quote id={v.id} p={row.after} />
        </div>
      </div>
    );
  }
  return (
    <div className="paper-stack">
      <h3>
        Version {previous.number} → {v.number} · {data.changes.length} aligned
        changes
      </h3>
      {data.clipped && (
        <p role="alert">
          Partial comparison. Only the first {data.limit} passages per version
          were aligned. Read both PDFs.
        </p>
      )}
      {data.sampled && (
        <p>
          Semantic matching covers up to {data.semantic_limit} passages per
          version, prioritizing changes. Check all concerns manually.
        </p>
      )}
      {!data.semantic && (
        <p>Semantic comparison unavailable. Check the text changes below.</p>
      )}
      <p>
        Compare section and sentence changes. Cosine indicates text similarity.
        Only an editor can confirm that a concern is addressed.
      </p>
      <details>
        <summary>View text differences</summary>
        {data.changes.length === 0 && (
          <p>No changes detected in the compared text.</p>
        )}
        {data.changes.map((c, i) => (
          <div className="desk-row" key={i}>
            <p>
              {!c.before ? "Added" : !c.after ? "Removed" : "Replaced"}
              {c.similarity != null && " · cosine " + c.similarity}
            </p>
            {pair(c)}
          </div>
        ))}
      </details>
      <h3>Reviewer concerns · {data.concerns.length}</h3>
      {data.concerns.map((c) => (
        <article key={c.key} className="paper-stack desk-row">
          <strong>
            R{c.reviewer} · {c.text}
          </strong>
          <p>
            Suggested · {c.suggested}. {c.reason}
          </p>
          {pair(c)}
          <Judgment
            save={save}
            decision={c.decision}
            kind="concern"
            item={c.key}
            initial="Requires Manual Verification"
            options={[
              "Requires Manual Verification",
              "Addressed",
              "Partially Addressed",
              "Unaddressed",
            ]}
          />
        </article>
      ))}
    </div>
  );
}

function Letter({
  title,
  button,
  disabled,
  initial,
  comments,
  replies,
  send,
}: {
  title: string;
  button: string;
  disabled: boolean;
  initial?: string;
  comments?: { body: string }[];
  replies?: string[] | null;
  send: (value: string, replies: string[]) => void;
}) {
  return (
    <form
      className="paper-stack"
      onSubmit={(e) => {
        const f = fields(e);
        send(String(f.get("note")), f.getAll("reply").map(String));
      }}
    >
      <label>
        {title}
        <textarea
          name="note"
          minLength={3}
          required
          maxLength={12000}
          rows={5}
          defaultValue={initial}
        />
      </label>
      {comments?.map((c, i) => (
        <label key={i}>
          Reply to comment {i + 1} · {c.body}
          <textarea
            name="reply"
            required
            minLength={3}
            maxLength={4000}
            defaultValue={replies?.[i]}
          />
        </label>
      ))}
      <button className="primary" disabled={disabled}>
        {button}
      </button>
    </form>
  );
}

export function Rounds({
  paper,
  versions,
  author,
  busy,
  mutate,
}: Props & { author: boolean }) {
  const path = "/manuscripts/" + paper.id;
  return (
    <section className="panel paper-stack analysis-desk">
      <h2>Revision history</h2>
      {versions.map((v) => (
        <div className="desk-row" key={v.id}>
          <strong>Version {v.number}</strong>{" "}
          {v.uploads?.length ? (
            <a target="_blank" rel="noreferrer" href={documentUrl(v.id)}>
              Open PDF
            </a>
          ) : null}
          {v.letter && (
            <p>
              <strong>Author response</strong> · {v.letter}
            </p>
          )}
          {v.replies?.map((r, i) => (
            <p key={i}>
              <strong>Reply to comment {i + 1}</strong> · {r}
            </p>
          ))}
          {v.request && !v.released && (
            <p>
              <strong>Editor request</strong> · {v.request}
            </p>
          )}
        </div>
      ))}
      {author && paper.state === "RevisionRequested" && (
        <>
          <p>
            Describe the changes, then upload the revised PDF in the new draft.
            The previous submission stays on file.
          </p>
          <Letter
            title="Response to the editor"
            button="Create revised draft"
            disabled={busy}
            comments={versions[0].released?.feedback}
            send={(text, replies) =>
              void mutate(path + "/revisions", { text, replies })
            }
          />
        </>
      )}
      {author && paper.state === "Draft" && (
        <>
          <p>
            Upload a new PDF, keep the author emails unchanged and check your
            letter before submitting.
          </p>
          <details>
            <summary>Edit response letter</summary>
            <Letter
              title="Response to the editor"
              button="Save letter"
              disabled={busy}
              initial={versions[0].letter ?? ""}
              comments={versions[1]?.released?.feedback}
              replies={versions[0].replies}
              send={(text, replies) =>
                void mutate(
                  path + "/response-letter",
                  { text, replies },
                  "PATCH",
                )
              }
            />
          </details>
        </>
      )}
    </section>
  );
}

const tools = [
  { name: "Reporting checklist", key: "reporting", icon: ClipboardCheck },
  { name: "Review differences", key: "disagreement", icon: ChartNoAxesColumn },
  { name: "Compare versions", key: "comparison", icon: GitCompareArrows },
  { name: "Editorial decision", key: "request", icon: Mail },
];
export function AnalysisDesk({ paper, versions, me }: Props & { me: Account }) {
  const [tab, setTab] = useState("");
  const [version, setVersion] = useState(paper.version_id);
  const [profile, setProfile] = useState("machine_learning");
  const [tick, setTick] = useState(0);
  const [loaded, setLoaded] = useState<{
    key: string;
    data?: Scores | Report | Diff;
    error?: string;
  }>();
  const v = versions.find((x) => x.id === version) ?? versions[0];
  const previous = versions.find((x) => x.number === v.number - 1);
  const base = "/editor/versions/" + v.id;
  const url =
    base + "/" + tab + (tab === "reporting" ? "?profile=" + profile : "");
  const key = url + "#" + tick;
  const refresh = () => setTick((n) => n + 1);
  useEffect(() => {
    if (!tab || tab === "request") return;
    let live = true;
    api<Report | Scores | Diff>(url)
      .then((data) => {
        if (live) setLoaded({ key, data });
      })
      .catch((e) => {
        if (live) setLoaded({ key, error: message(e) });
      });
    return () => {
      live = false;
    };
  }, [key, tab, url]);
  const save: Save = async (kind, item, status, reason) => {
    await api(
      base + "/judgments",
      "POST",
      { kind, item, status, reason },
      me,
      paper.revision,
    );
    refresh();
  };
  const editable = version === paper.version_id ? save : undefined;
  const result = loaded?.key === key ? loaded : undefined;
  const data = result?.data;
  return (
    <section
      className="panel analysis-desk paper-stack"
      aria-label="Editorial analysis"
    >
      <div className="row between">
        <h2>Editorial analysis</h2>
        {versions.length > 1 && (
          <label>
            Version
            <select
              value={version}
              onChange={(e) => {
                setVersion(e.target.value);
                setTab("");
                refresh();
              }}
            >
              {versions
                .filter((x) => x.extracted)
                .map((x) => (
                  <option key={x.id} value={x.id}>
                    Version {x.number}
                  </option>
                ))}
            </select>
          </label>
        )}
      </div>
      <div className="row">
        {tools
          .filter(
            (t) =>
              (t.key !== "comparison" || previous) &&
              (t.key !== "request" || editable),
          )
          .map((t) => (
            <button
              key={t.key}
              type="button"
              className="secondary row"
              aria-pressed={tab === t.key}
              onClick={() => {
                setTab(tab === t.key ? "" : t.key);
                refresh();
              }}
            >
              <t.icon size={16} />
              {t.name}
            </button>
          ))}
      </div>
      {tab === "request" ? (
        <Decision paper={paper} me={me} reload={() => location.reload()} />
      ) : (
        tab && (
          <>
            <div className="row between">
              {tab === "reporting" && (
                <label>
                  Study profile
                  <select
                    value={profile}
                    onChange={(e) => setProfile(e.target.value)}
                  >
                    <option value="machine_learning">Machine learning</option>
                    <option value="empirical">Other empirical study</option>
                    <option value="conceptual">Conceptual proposal</option>
                  </select>
                </label>
              )}
              <button className="text-button" onClick={refresh}>
                Refresh report
              </button>
            </div>
            {!result ? (
              <p role="status">Reading version {v.number}…</p>
            ) : result.error ? (
              <p role="alert" className="error">
                {result.error}
              </p>
            ) : (
              data &&
              ("criteria" in data ? (
                <Spread data={data} save={editable} />
              ) : "items" in data ? (
                <Checklist data={data} save={editable} id={v.id} />
              ) : (
                previous && (
                  <Comparison
                    data={data}
                    v={v}
                    previous={previous}
                    save={editable}
                  />
                )
              ))
            )}
          </>
        )
      )}
    </section>
  );
}
