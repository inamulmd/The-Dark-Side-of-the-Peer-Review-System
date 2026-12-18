import Link from "next/link";
import { useEffect, useState } from "react";
import { api, message } from "@/lib/api";
import { label } from "@/features/review/types";

type Stats = {
  total: number;
  counts: Record<string, number>;
  hours: number | null;
  charts: Record<string, Record<string, number>>;
  items: {
    id: string;
    title: string;
    state: string;
    number: number;
    completed: number;
    active: number;
    pending: number;
    disagreement: boolean;
    overdue: number;
    matches: number;
    confirmed: boolean;
    conflicts: number;
  }[];
};

export function Analytics() {
  const [show, toggle] = useState(false);
  const [filter, apply] = useState("");
  const [offset, page] = useState(0);
  const [tick, refresh] = useState(0);
  const [data, set] = useState<Stats>();
  const [chart, choose] = useState("Monthly submissions");
  const [error, fail] = useState("");
  const path = "/editor/analytics?" + filter;
  const query = path + "&offset=" + offset;
  useEffect(() => {
    if (!show) return;
    let live = true;
    api<Stats>(query)
      .then((x) => {
        if (live) set(x);
      })
      .catch((e) => {
        if (live) fail(message(e));
      });
    return () => {
      live = false;
    };
  }, [query, show, tick]);
  const bars = Object.entries(data?.charts[chart] ?? {});
  const max = Math.max(1, ...bars.map(([, n]) => n));
  function update(i: number) {
    page(i);
    set(undefined);
    fail("");
    refresh((t) => t + 1);
  }
  return (
    <section className="panel submissions analysis-desk paper-stack editor-stats">
      <div className="row between">
        <h2>Editorial analytics</h2>
        <button
          className="secondary"
          aria-expanded={show}
          onClick={() => {
            toggle(!show);
            update(0);
          }}
        >
          {show ? "Close report" : "View report"}
        </button>
      </div>
      {show && (
        <>
          <p>
            Latest submitted round of each manuscript assigned to you. Dates use
            UTC. An alert invites closer inspection.
          </p>
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              const params = new URLSearchParams();
              new FormData(e.currentTarget).forEach((v, k) => {
                if (v) params.set(k, String(v));
              });
              apply(params.toString());
              update(0);
            }}
          >
            <label>
              Search title
              <input name="q" type="search" maxLength={500} />
            </label>
            <label>
              Stage
              <select name="state">
                <option value="">All stages</option>
                {[
                  "Submitted",
                  "Screening",
                  "Processing",
                  "Failed",
                  "Extracted",
                  "RevisionRequested",
                  "Accepted",
                  "Rejected",
                  "Archived",
                ].map((x) => (
                  <option key={x} value={x}>
                    {x === "RevisionRequested" ? "Revision requested" : x}
                  </option>
                ))}
              </select>
            </label>
            <label>
              From
              <input type="date" name="start" />
            </label>
            <label>
              Through
              <input type="date" name="end" />
            </label>
            <button className="primary">Apply filters</button>
          </form>
          {error ? (
            <p role="alert" className="error">
              {error}
            </p>
          ) : !data ? (
            <p role="status">Loading report…</p>
          ) : !data.total ? (
            <p>No assigned submissions match these filters.</p>
          ) : (
            <>
              <div className="row between">
                <h3>
                  {data.total} {data.total === 1 ? "submission" : "submissions"}
                </h3>
                <a href={"/api/v1" + path + "&download=true"} download>
                  Export filtered JSON
                </a>
              </div>
              <div className="ed-counts">
                {Object.entries(data.counts).map(([k, v]) => (
                  <div key={k}>
                    <strong>{v}</strong>
                    {label(k)}
                  </div>
                ))}
                <div>
                  <strong>
                    {data.hours == null ? "—" : data.hours + " h"}
                  </strong>
                  Mean review time
                </div>
              </div>
              <p>
                Review time starts at acceptance. AI suggestions count
                successful jobs on completed assignments. Conflict, similarity
                and review difference counts are per manuscript.
              </p>
              <label>
                Breakdown
                <select value={chart} onChange={(e) => choose(e.target.value)}>
                  {Object.keys(data.charts).map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
              </label>
              {bars.length ? (
                <div className="ed-bars">
                  {bars.map(([name, n]) => (
                    <div key={name}>
                      <span>{name}</span>
                      <meter min={0} max={max} value={n} aria-label={name} />
                      <strong>{n}</strong>
                    </div>
                  ))}
                </div>
              ) : (
                <p>No data for this breakdown.</p>
              )}
              <div>
                {data.items.map((row) => (
                  <div className="desk-row" key={row.id}>
                    <Link href={"/manuscripts/" + row.id}>{row.title}</Link>
                    <p>
                      Version {row.number} ·{" "}
                      {row.state === "RevisionRequested"
                        ? "Revision requested"
                        : row.state}{" "}
                      · {row.completed} reviewed · {row.active} active ·{" "}
                      {row.pending} pending
                    </p>
                    <strong>
                      {[
                        row.overdue > 0 && "Overdue",
                        row.disagreement && "Check review differences",
                        row.matches > 0 && "Inspect matches",
                        (row.confirmed || row.conflicts > 0) &&
                          "Conflict recorded",
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </strong>
                  </div>
                ))}
              </div>
              <div className="row between">
                <button
                  className="secondary"
                  disabled={!offset}
                  onClick={() => update(offset - 10)}
                >
                  Previous
                </button>
                <span>
                  {offset + 1}–{offset + data.items.length} of {data.total}
                </span>
                <button
                  className="secondary"
                  disabled={offset + 10 >= data.total}
                  onClick={() => update(offset + 10)}
                >
                  Next
                </button>
              </div>
            </>
          )}
        </>
      )}
    </section>
  );
}
