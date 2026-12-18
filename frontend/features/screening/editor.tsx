import { useEffect, useState, type FormEvent } from "react";
import { Network, RefreshCw, Send } from "lucide-react";
import { api, message, type Account } from "@/lib/api";
import { stamp, type Paper } from "@/features/submissions/types";
import { openOffer, type Offer } from "./invitations";
import { History } from "@/features/review/history";

type Fact = {
  id?: string;
  kind?: string;
  label?: string;
  via?: string;
  source: string;
  occurred?: string;
  ended?: string;
  observed_at?: string;
};
type Decision = {
  result: string;
  rationale: string;
  at: string;
  editor: string;
  evidence: { rule: string };
};
type Alert = {
  id: string;
  category: string;
  path: string[];
  rule: string;
  sources: Fact[];
  resolution: Decision | null;
};
type Person = {
  id: string;
  name: string;
  state: string;
  reasons: string[];
  findings: Alert[];
  history: Decision[];
  links: Fact[];
};
type Check = { items: Person[]; years: number; policy: string };
type Ranking = {
  job: { id: string };
  candidates: { id: string; state: string; ranks: object }[];
};
type Write = (path: string, body: object, notice: string) => Promise<void>;
const links: Record<string, string> = {
  coauthor: "Coauthorship",
  supervisor: "Reviewer supervised author",
  supervisee: "Author supervised reviewer",
  project: "Shared project",
  collaboration: "Professional collaboration",
  declaration: "Declared conflict",
  reviewer_work: "Reviewer and collaborator on a work",
  author_work: "Author and collaborator on a work",
};
const rule = (k: string) => links[k] ?? k.replaceAll("_", " ");
function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.currentTarget)) as Record<
    string,
    string
  >;
}

function Evidence({
  person,
  write,
  paper,
}: {
  person: Person;
  write: Write;
  paper: Paper;
}) {
  const [chosen, setChosen] = useState("");
  const findings = person.findings;
  const visible = findings.find((a) => a.id === chosen) ?? findings[0];
  return (
    <>
      <div className="row between">
        <h3>{person.name}</h3>
        <span className="stage">
          {person.state === "eligible" ? "Direct checks passed" : person.state}
        </span>
      </div>
      {person.reasons.length > 0 && (
        <p>{person.reasons.map(rule).join(" · ")}</p>
      )}
      {!visible ? (
        <p>
          No known conflict in the available records. Missing relationships may
          still exist.
        </p>
      ) : (
        <>
          <div className="row">
            {findings.map((a, i) => (
              <button
                className="secondary"
                type="button"
                aria-pressed={visible.id === a.id}
                onClick={() => setChosen(a.id)}
                key={a.id + i}
              >
                {i + 1}. {rule(a.rule)}
              </button>
            ))}
          </div>
          <div className="relationship" key={visible.id}>
            <strong>
              {visible.category} · {rule(visible.rule)}
            </strong>
            <ol aria-label="Relationship path">
              {[person.name, ...visible.path].map((node, i) => (
                <li key={i}>{node}</li>
              ))}
            </ol>
            {visible.sources.map((s, i) => (
              <p key={i}>
                Source · {s.source} {s.occurred && " · " + s.occurred}{" "}
                {s.ended && " to " + s.ended}{" "}
                {s.observed_at && " · recorded " + stamp(s.observed_at)}
              </p>
            ))}
            {visible.category === "indirect" && (
              <p>A shared collaborator alone does not block an invitation.</p>
            )}
            {visible.category === "confirmed" && (
              <p>Confirmed conflict. Invitations are blocked.</p>
            )}
            {visible.resolution ? (
              <p>
                Decision · {visible.resolution.result} ·{" "}
                {visible.resolution.rationale}
              </p>
            ) : (
              ["potential", "insufficient"].includes(visible.category) && (
                <form
                  className="paper-stack"
                  onSubmit={(e) => {
                    const data = values(e);
                    void write(
                      "/editor/conflicts/" + visible.id + "/resolve",
                      {
                        version_id: paper.version_id,
                        reviewer: person.id,
                        ...data,
                      },
                      "Decision recorded. Refresh the ranking.",
                    );
                  }}
                >
                  <label>
                    Investigation outcome
                    <select name="result" required defaultValue="">
                      <option value="" disabled>
                        Choose an outcome
                      </option>
                      <option value="clear">Clear this hold</option>
                      <option value="confirm">
                        Confirm conflict and block
                      </option>
                    </select>
                  </label>
                  <label>
                    Evidence and rationale
                    <textarea
                      required
                      minLength={3}
                      maxLength={1000}
                      name="rationale"
                    />
                  </label>
                  <button className="secondary">Record decision</button>
                </form>
              )
            )}
          </div>
          <details>
            <summary>All evidence paths ({findings.length})</summary>
            <table className="evidence-table">
              <thead>
                <tr>
                  <th>Rule</th>
                  <th>Path</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {findings.map((a, i) => (
                  <tr key={i}>
                    <td>
                      {rule(a.rule)} · {a.category}
                    </td>
                    <td>{[person.name, ...a.path].join(" → ")}</td>
                    <td>
                      {a.sources
                        .map((s) =>
                          [s.source, s.occurred].filter(Boolean).join(" · "),
                        )
                        .join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
      {!!person.history.length && (
        <details>
          <summary>Resolution history</summary>
          {person.history.map((d, i) => (
            <p key={i}>
              {stamp(d.at)} · {rule(d.evidence.rule)} · {d.result} ·{" "}
              {d.rationale} · Editor {d.editor}
            </p>
          ))}
        </details>
      )}
      {!!person.links.length && (
        <details>
          <summary>Recorded relationships ({person.links.length})</summary>
          {person.links.map((l) => (
            <p key={l.id}>
              {rule(l.kind!)} · {l.label} · {l.source} {l.via} {l.occurred}
            </p>
          ))}
        </details>
      )}
    </>
  );
}

function Relationship({
  paper,
  person,
  write,
}: {
  paper: Paper;
  person: Person;
  write: Write;
}) {
  const [kind, setKind] = useState("coauthor");
  const joint = kind.endsWith("_work");
  return (
    <details>
      <summary>Add relationship evidence</summary>
      <p>
        Record a documented fact for this reviewer and author. Confirmed facts
        block invitations. Add both works with the same verified collaborator ID
        to trace an indirect path.
      </p>
      <form
        className="paper-stack"
        onSubmit={(e) => {
          const d = values(e);
          void write(
            "/editor/versions/" + paper.version_id + "/relationships",
            {
              ...d,
              kind,
              author_index: Number(d.author_index),
              reviewer: person.id,
              occurred: d.occurred || null,
              ended: d.ended || null,
              verified: !!d.verified,
            },
            "Relationship recorded. Check the updated findings.",
          );
        }}
      >
        <label>
          Submitted author
          <select name="author_index">
            {paper.metadata.authors.map((a, i) => (
              <option key={i} value={i}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Relationship type
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            {Object.entries(links).map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label>
          {joint ? "Distinct work identifier" : "Work, project or relationship"}
          <input name="label" required maxLength={240} />
        </label>
        {joint && (
          <label>
            Verified collaborator ID
            <input required name="via" minLength={2} maxLength={120} />
          </label>
        )}
        <label>
          Publication or start date
          <input type="date" name="occurred" required={joint} />
        </label>
        {["project", "collaboration", "supervisor", "supervisee"].includes(
          kind,
        ) && (
          <label>
            End date (optional)
            <input name="ended" type="date" />
          </label>
        )}
        <label>
          Evidence source
          <input name="source" required minLength={3} maxLength={1000} />
        </label>
        <label className="choice">
          <input
            type="checkbox"
            name="verified"
            required={joint || kind === "declaration"}
          />
          I verified the identities and evidence.
        </label>
        <button className="secondary">Save relationship</button>
      </form>
    </details>
  );
}

function SendOffer({
  person,
  paper,
  report,
  offers,
  write,
}: {
  person: Person;
  paper: Paper;
  report?: Ranking;
  offers: Offer[];
  write: Write;
}) {
  const [replace, setReplace] = useState("");
  if (paper.mode !== "single_blind")
    return (
      <p>
        Double-blind invitations require a cleared anonymous PDF. Invitations
        are unavailable for this version.
      </p>
    );
  if (person.state !== "eligible") return null;
  if (
    !report?.candidates.some(
      (r) =>
        r.id === person.id &&
        r.state === "eligible" &&
        Object.keys(r.ranks).length,
    )
  )
    return (
      <p>
        Build a current index and rank reviewers to check expertise and
        availability before inviting.
      </p>
    );
  return (
    <details>
      <summary>Invite this reviewer</summary>
      <p>
        The invitation reserves one slot. Enter both times in your local time
        zone.
      </p>
      <form
        className="paper-stack"
        onSubmit={(e) => {
          const d = values(e);
          void write(
            replace ? "/editor/reassign-reviewer" : "/editor/assign-reviewer",
            {
              version_id: paper.version_id,
              run_id: report.job.id,
              candidate_id: person.id,
              expires: new Date(d.expires).toISOString(),
              deadline: new Date(d.deadline).toISOString(),
              ...(replace ? { previous_id: replace, reason: d.reason } : {}),
            },
            "Invitation sent. Capacity is reserved until the response deadline.",
          );
        }}
      >
        {offers.length > 0 && (
          <label>
            Assignment action
            <select
              value={replace}
              onChange={(e) => setReplace(e.target.value)}
            >
              <option value="">Invite an additional reviewer</option>
              {offers.map((o) => (
                <option key={o.id} value={o.id}>
                  Replace {o.reviewer_name}
                </option>
              ))}
            </select>
          </label>
        )}
        {replace && (
          <label>
            Reason for replacement
            <input required name="reason" minLength={3} maxLength={1000} />
          </label>
        )}
        <label>
          Respond by
          <input name="expires" required type="datetime-local" />
        </label>
        <label>
          Review due
          <input name="deadline" required type="datetime-local" />
        </label>
        <button className="primary compact">
          <Send size={15} />
          {replace ? "Replace and invite" : "Send invitation"}
        </button>
      </form>
    </details>
  );
}

export function Screening({
  paper,
  me,
  report,
  refresh,
}: {
  paper: Paper;
  me: Account;
  report?: Ranking;
  refresh?: () => Promise<void>;
}) {
  const [data, setData] = useState<Check>();
  const [offers, setOffers] = useState<Offer[]>([]);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  const version = paper.version_id;
  useEffect(() => {
    let live = true;
    Promise.all([
      api<Check>("/editor/versions/" + version + "/conflicts"),
      api<{ items: Offer[] }>("/invitations?version_id=" + version),
    ])
      .then(([d, list]) => {
        if (live) {
          setData(d);
          setOffers(list.items);
          setBusy(false);
        }
      })
      .catch((e) => {
        if (live) {
          setData(undefined);
          setError(message(e));
          setBusy(false);
        }
      });
    return () => {
      live = false;
    };
  }, [version, tick, report?.job.id]);
  const write: Write = async (path, body, notice) => {
    setBusy(true);
    setError("");
    setNote("");
    try {
      await api(path, "POST", body, me, paper.revision);
      setNote(notice);
    } catch (e) {
      setError(message(e));
    } finally {
      setTick((n) => n + 1);
      void refresh?.();
    }
  };
  const person = data?.items.find((p) => p.id === selected) ?? data?.items[0];
  return (
    <section
      id="invite-reviewer"
      className="paper-stack screening"
      aria-label="Conflict checks and invitations"
    >
      <div>
        <h2 className="row">
          <Network size={19} />
          Conflicts and invitations
        </h2>
        <p>
          Checks cover all submitted authors, current affiliations, declarations
          and recorded relationships. Verified coauthorship in the past{" "}
          {data?.years ?? 3} years blocks an invitation.
        </p>
      </div>
      <button
        className="text-button row"
        type="button"
        disabled={busy}
        onClick={() => {
          setError("");
          setNote("");
          setTick((n) => n + 1);
          void refresh?.();
        }}
      >
        <RefreshCw size={14} />
        Refresh checks
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {note && (
        <p role="status" className="model-note">
          {note}
        </p>
      )}
      {data && !person && <p>No active reviewers are listed.</p>}
      {data && person && (
        <fieldset className="paper-stack" disabled={busy}>
          <label>
            Inspect reviewer
            <select
              value={person.id}
              onChange={(e) => setSelected(e.target.value)}
            >
              {data.items.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </label>
          <div className="paper-stack" key={person.id + tick}>
            <Evidence person={person} write={write} paper={paper} />
            <Relationship person={person} write={write} paper={paper} />
            <SendOffer
              person={person}
              paper={paper}
              report={report}
              offers={offers.filter(openOffer)}
              write={write}
            />
          </div>
        </fieldset>
      )}
      <div>
        <h3>Invitations and assignments ({offers.length})</h3>
        {!offers.length && <p>No invitations sent for this version.</p>}
        {offers.map((o) => (
          <article key={o.id} className="topic-row">
            <div className="row between">
              <strong>{o.reviewer_name}</strong>
              <span className="stage">{o.state}</span>
            </div>
            <p>
              {o.state === "pending"
                ? "Respond by " + stamp(o.expires)
                : "Review due " + stamp(o.deadline)}
            </p>
            {o.reason && <p>{o.reason}</p>}
            {o.state === "completed" && <History id={o.id} />}
            {o.state === "conflict" && o.accepted_at && (
              <p>Review excluded due to a declared conflict.</p>
            )}
            {openOffer(o) && (
              <details>
                <summary>Revoke access</summary>
                <form
                  className="paper-stack"
                  onSubmit={(e) => {
                    const d = values(e);
                    void write(
                      "/editor/revoke",
                      {
                        version_id: version,
                        target_id: o.id,
                        reason: d.reason,
                      },
                      "Access revoked and slot released.",
                    );
                  }}
                >
                  <label>
                    Reason for revocation
                    <input
                      name="reason"
                      required
                      minLength={3}
                      maxLength={1000}
                    />
                  </label>
                  <button className="secondary" disabled={busy}>
                    Confirm revocation
                  </button>
                </form>
              </details>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}
