import { useState } from "react";
import { Screening } from "@/features/screening/editor";
import { Download, ListOrdered, SlidersHorizontal } from "lucide-react";
import { api, type Account } from "@/lib/api";
import { stamp, type Paper } from "@/features/submissions/types";
import { useRecord } from "@/features/semantic/indexing";

const methods = {
  D: "Hybrid",
  C: "Semantic similarity",
  B: "TF-IDF",
  A: "Keyword overlap",
};
const factors = {
  S: "Profile",
  E: "Expertise",
  P: "Publications",
  A: "Availability",
  T: "Timeliness",
};
type Method = keyof typeof methods;
type Factor = keyof typeof factors;
type Values = Record<Factor, number | null>;
type Weights = Record<Factor, number>;
const defaults: Weights = { S: 40, E: 25, P: 15, A: 10, T: 10 };
const keys = Object.keys(factors) as Factor[];
const reasons: Record<string, string> = {
  author: "Manuscript author",
  handling_editor: "Handling editor",
  duplicate_assignment: "Already assigned or invited",
  shared_institution: "Current institution matches an author",
  name_overlap: "Possible author name match",
  missing_affiliation: "No current affiliation on file",
  no_content: "No usable expertise evidence",
  at_capacity: "All slots occupied",
  declared_conflict: "Declared conflict",
  confirmed_conflict: "Confirmed conflict",
  incomplete_coverage: "Conflict checks incomplete",
  unresolved_identity: "Identity needs review",
};
type Candidate = {
  id: string;
  name: string;
  domains: string[];
  state: "eligible" | "hold" | "excluded";
  reasons: string[];
  scores: Record<Method, number | null>;
  ranks: Partial<Record<Method, number>>;
  load: {
    assigned: number;
    reserved: number;
    capacity: number;
    overdue: number;
    completed: number;
    on_time: number;
  };
  features: {
    values: Values;
    effective: Weights;
    contributions: Values;
    missing: Factor[];
    sparse: boolean;
  } | null;
  evidence: {
    id: string;
    title: string;
    published: string;
    value: number;
    cosine: number;
  }[];
  omitted: Record<string, number>;
  work_count: number;
  raw_cosine: number | null;
  profile: string;
  concepts: { term: string; weight: number }[];
  duplicate_profile: boolean;
  matches: string[];
  keyword_basis: string;
  keyword_matches: string[];
  shared_terms: string[];
};
type Job = {
  id: string;
  status: string;
  error_code: string | null;
  weights: Weights;
  k: number;
  policy: string;
  finished_at: string;
};
type Report = {
  job: Job;
  candidates: Candidate[];
  shortlists: Record<Method, string[]>;
  cutoff: string;
  fields: string[];
};
type State = Report | { job: Job | null; stale?: boolean };
const fmt = (n: number | null) => (n == null ? "—" : n.toFixed(3));
const describe = (items: string[]) => items.join(", ") || "None";
function Load({ load: l }: { load: Candidate["load"] }) {
  return (
    <p>
      {Math.max(0, l.capacity - l.assigned - l.reserved)} of {l.capacity} slots
      free · {l.assigned} active · {l.reserved} reserved · {l.overdue} overdue
    </p>
  );
}
function Match({
  item: r,
  method,
  job,
}: {
  item: Candidate;
  method: Method;
  job: Job;
}) {
  const f = r.features;
  if (!f) return null;
  return (
    <article className="source-section match">
      <div className="row between">
        <h3>
          #{r.ranks[method]} {r.name}
        </h3>
        <span className="stage">
          {methods[method]} {fmt(r.scores[method])}
        </span>
      </div>
      <p>
        {r.domains.join(" · ") || "No domain listed"} · Passed direct checks
      </p>
      <Load load={r.load} />
      {method === "A" ? (
        <p>
          Shared {r.keyword_basis} terms · {describe(r.keyword_matches)}
        </p>
      ) : method === "B" ? (
        <p>Shared TF-IDF terms · {describe(r.shared_terms)}</p>
      ) : method === "C" ? (
        <p>Title and abstract compared with “{r.profile}”</p>
      ) : (
        <p>Matched expertise · {describe(r.matches)}</p>
      )}
      {f.sparse && (
        <p className="quality">
          Limited evidence. Only one content signal is available.
        </p>
      )}
      <details>
        <summary>How this reviewer scored</summary>
        <div className="comparison">
          {(Object.keys(methods) as Method[]).map((m) => (
            <div key={m}>
              <span>{methods[m]}</span>
              <strong>{fmt(r.scores[m])}</strong>
            </div>
          ))}
        </div>
        {r.scores.B === null && (
          <p>
            TF-IDF needs text from both sides that uses terms in the fitted
            vocabulary.
          </p>
        )}
        <h4>Hybrid calculation</h4>
        <table className="breakdown">
          <thead>
            <tr>
              <th>Signal</th>
              <th>Value</th>
              <th>Weight</th>
              <th>Points</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => (
              <tr key={k}>
                <th scope="row">{factors[k]}</th>
                <td>{fmt(f.values[k])}</td>
                <td>{(100 * f.effective[k]).toFixed(1)}%</td>
                <td>{fmt(f.contributions[k])}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colSpan={3}>
                Hybrid score
              </th>
              <td>{fmt(r.scores.D)}</td>
            </tr>
          </tfoot>
        </table>
        <p>
          Each row shows the value multiplied by its effective weight. The total
          uses unrounded points. Export full scores to check the sum.
        </p>
        <p>
          Requested weights ·{" "}
          {keys
            .map(
              (k) =>
                factors[k] +
                " " +
                Number((job.weights[k] * 100).toFixed(2)) +
                "%",
            )
            .join(" · ")}
        </p>
        {f.missing.length > 0 && (
          <p>
            Missing {f.missing.map((k) => factors[k].toLowerCase()).join(", ")}.
            Content weights are shared across available signals with positive
            weights.
          </p>
        )}
        <h4>Profile and expertise</h4>
        <p>
          {r.duplicate_profile
            ? "Profile text repeats other evidence or lacks usable terms. It was omitted."
            : r.profile || "No interests supplied"}
        </p>
        <p>
          Raw profile cosine {fmt(r.raw_cosine)} · Matched tags ·{" "}
          {describe(r.matches)}
        </p>
        {f.values.E !== null && (
          <details>
            <summary>How tag coverage is weighted</summary>
            <p>
              Coverage divides the weight of matched terms by the total weight
              of all manuscript terms. Rarer terms carry more weight.
            </p>
            {r.concepts.map(({ term, weight }) => (
              <p key={term}>
                {term} · {fmt(weight)} ·{" "}
                {r.matches.includes(term) ? "Matched" : "No match"}
              </p>
            ))}
          </details>
        )}
        <h4>Publication evidence</h4>
        {r.evidence.map((w) => (
          <p key={w.id}>
            {w.title} · {w.published} · cosine {fmt(w.cosine)} · contributes{" "}
            {fmt(w.value)} to the mean
          </p>
        ))}
        {!r.evidence.length ? (
          <p>No verified earlier works qualified.</p>
        ) : (
          <p>
            Showing {r.evidence.length} of {r.work_count} eligible works.
          </p>
        )}
        {Object.entries(r.omitted).map(([why, n]) => (
          <p key={why}>
            {n} omitted · {why.replaceAll("_", " ")}
          </p>
        ))}
        <h4>Completion history</h4>
        <p>
          {r.load.completed
            ? r.load.on_time +
              " on time out of " +
              r.load.completed +
              " completed."
            : "No completed reviews. The starting value is 0.5."}{" "}
          Timeliness adds two on-time reviews to four assumed completions.
        </p>
      </details>
    </article>
  );
}

function Results({ report }: { report: Report }) {
  const [method, setMethod] = useState<Method>("D");
  const { job, candidates, shortlists } = report;
  const byId = new Map(candidates.map((r) => [r.id, r]));
  const selected = shortlists[method];
  const eligible = candidates.filter((r) => r.state === "eligible");
  const groups = [
    { label: "On hold", items: candidates.filter((r) => r.state === "hold") },
    {
      label: "Excluded",
      items: candidates.filter((r) => r.state === "excluded"),
    },
    {
      label: "Missing a score for this method",
      items: eligible.filter((r) => r.scores[method] == null),
    },
  ];
  return (
    <div className="paper-stack">
      <div className="row between">
        <label>
          Ranking method
          <select
            value={method}
            onChange={(e) => setMethod(e.target.value as Method)}
          >
            {Object.entries(methods).map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <a
          className="row"
          download={"ranking-" + job.id + ".json"}
          href={"/api/v1/ai/jobs/" + job.id + "/result"}
        >
          <Download size={15} />
          Export full scores
        </a>
      </div>
      <div className="model-note" role="status">
        <strong>
          {selected.length} of {job.k} requested · {eligible.length} eligible ·{" "}
          {candidates.length} opted in
        </strong>
        <details>
          <summary>Run details</summary>
          <p>
            {stamp(job.finished_at)} · {job.id}
          </p>
          <p>
            Hybrid input · {report.fields.join(", ")}. Publications must predate{" "}
            {report.cutoff}.
          </p>
          <p>Scoring policy</p>
          <code>{job.policy}</code>
        </details>
      </div>
      {!candidates.length ? (
        <p>
          No reviewers have opted in yet. Reviewers can list their profile under
          My expertise.
        </p>
      ) : !selected.length ? (
        <p>No eligible reviewer has a score for this method.</p>
      ) : null}
      {selected.map((id) => (
        <Match key={id} item={byId.get(id)!} method={method} job={job} />
      ))}
      {groups.map(
        (g) =>
          g.items.length > 0 && (
            <details key={g.label} className="topic-row">
              <summary>
                {g.label} ({g.items.length})
              </summary>
              {g.items.map((r) => (
                <article key={r.id} className="topic-row">
                  <strong>{r.name}</strong>
                  <p>
                    {r.reasons.length
                      ? r.reasons.map((k) => reasons[k] ?? k).join(" · ")
                      : "Insufficient evidence for the selected method and weights."}
                  </p>
                  <Load load={r.load} />
                </article>
              ))}
            </details>
          ),
      )}
    </div>
  );
}

export function Shortlist({ paper, me }: { paper: Paper; me: Account }) {
  const { result, error, busy, update } = useRecord<State>(
    "/versions/" + paper.version_id + "/recommendations",
  );
  const [weights, setWeights] = useState(defaults);
  const total = keys.reduce((sum, k) => sum + weights[k], 0);
  const valid = total === 100 && weights.S + weights.E + weights.P > 0;
  const job = result?.job;
  const running = job && ["queued", "running"].includes(job.status);
  return (
    <section className="paper-stack ranking" aria-label="Reviewer shortlist">
      <div>
        <h2>Reviewer shortlist</h2>
        <p>
          Compare four rankings of the same reviewers. Scores measure relative
          fit and cannot predict acceptance. Inspect conflict evidence before
          inviting a reviewer.
        </p>
      </div>
      <form
        className="paper-stack"
        onSubmit={(e) => {
          e.preventDefault();
          const k = Number(new FormData(e.currentTarget).get("k"));
          if (valid)
            void update(() =>
              api(
                "/ai/manuscripts/" + paper.id + "/recommend-reviewers",
                "POST",
                {
                  version_id: paper.version_id,
                  k,
                  weights: Object.fromEntries(
                    keys.map((key) => [key, weights[key] / 100]),
                  ),
                },
                me,
                paper.revision,
              ),
            );
        }}
      >
        <details>
          <summary>
            <SlidersHorizontal size={15} /> Adjust hybrid weights
          </summary>
          <div className="weight-grid">
            {keys.map((k) => (
              <label key={k}>
                {factors[k]} %
                <input
                  type="number"
                  required
                  min={0}
                  max={100}
                  step={1}
                  value={weights[k]}
                  onChange={(e) =>
                    setWeights({ ...weights, [k]: Number(e.target.value) })
                  }
                />
              </label>
            ))}
          </div>
          <div className="row between">
            <p aria-live="polite">
              Total {total}% ·{" "}
              {valid
                ? "Ready to rank"
                : "Use 100% and give at least one content signal positive weight."}
            </p>
            <button
              type="button"
              className="text-button"
              onClick={() => setWeights(defaults)}
            >
              Restore defaults
            </button>
          </div>
        </details>
        <div className="row">
          <label>
            Show up to{" "}
            <input
              type="number"
              name="k"
              min={1}
              max={50}
              defaultValue={5}
              required
            />
          </label>
          <button
            className="primary compact"
            disabled={!valid || busy || !!running}
          >
            <ListOrdered size={17} />
            Rank reviewers
          </button>
        </div>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {running && <p role="status">Comparing reviewers locally…</p>}
      {job?.status === "failed" && (
        <p className="error" role="alert">
          {job.error_code === "source_changed"
            ? "The inputs changed. Rank reviewers again."
            : "Ranking failed. Check the local encoder and retry."}
        </p>
      )}
      {result && "stale" in result && result.stale && (
        <p className="quality">
          The reviewer pool or evidence changed. Rank reviewers again.
        </p>
      )}
      {result && "candidates" in result && !busy && (
        <Results report={result} key={result.job.id} />
      )}
      <Screening
        paper={paper}
        me={me}
        report={result && "candidates" in result && !busy ? result : undefined}
        refresh={() => update(async () => {})}
      />
    </section>
  );
}
