import { useState, useEffect, type FormEvent } from "react";
import {
  api,
  roleLabels,
  message,
  type Account,
  type Role,
  type DirectoryEntry,
  type AuditEvent,
  type List,
} from "@/lib/api";

function Entry({
  entry,
  me,
  refresh,
}: {
  entry: DirectoryEntry;
  me: Account;
  refresh: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (
      !confirm("Save these access rights? The user will need to sign in again.")
    )
      return;
    setBusy(true);
    try {
      await api(
        "/admin/users/" + entry.id,
        "PATCH",
        {
          roles: ["author", ...data.getAll("role")],
          status: data.get("status"),
        },
        me,
        entry.revision,
      );
      refresh();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="entry">
      <summary>
        {entry.display_name} <span>{entry.email}</span>
        <span>{entry.status}</span>
      </summary>
      {entry.status === "pending" ? (
        <p>Awaiting email verification</p>
      ) : entry.id === me.id ? (
        <p>Another administrator must edit your access.</p>
      ) : (
        <form onSubmit={update}>
          <div className="check-grid">
            {(Object.keys(roleLabels) as Role[]).map((role) => (
              <label className="choice" key={role}>
                <input
                  disabled={role === "author"}
                  type="checkbox"
                  name="role"
                  value={role}
                  defaultChecked={entry.roles.includes(role)}
                />
                {roleLabels[role]}
              </label>
            ))}
          </div>
          <div className="row">
            <select
              aria-label="Account status"
              name="status"
              defaultValue={entry.status}
            >
              <option value="active">Active</option>
              <option value="disabled">Disabled</option>
            </select>
            <button disabled={busy} className="primary compact">
              Save access
            </button>
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </form>
      )}
    </details>
  );
}

export default function Governance({
  me,
  audit,
}: {
  me: Account;
  audit: boolean;
}) {
  const [people, setPeople] = useState<DirectoryEntry[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [more, setMore] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    const query = `?limit=20&cursor=${offset}&q=${encodeURIComponent(q)}`;
    const request = audit
      ? api<List<AuditEvent>>("/admin/audit" + query).then((d) => {
          if (live) {
            setEvents(d.items);
            setMore(d.next_cursor !== null);
          }
        })
      : api<List<DirectoryEntry>>("/admin/users" + query).then((d) => {
          if (live) {
            setPeople(d.items);
            setMore(d.next_cursor !== null);
          }
        });
    request.catch((e) => {
      if (live) setError(message(e));
    });
    return () => {
      live = false;
    };
  }, [q, offset, audit]);
  return (
    <section className="panel">
      <h2>{audit ? "Audit history" : "User access"}</h2>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {audit ? (
        events.map((e) => (
          <div key={e.id} className="entry">
            <b>{e.action.replaceAll("_", " ")}</b> ·{" "}
            {new Date(e.created_at).toLocaleString()}
            <p>
              Actor {e.actor ?? "system"} · Account {e.subject} {e.detail}
            </p>
          </div>
        ))
      ) : (
        <>
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              setOffset(0);
              setQ(String(new FormData(e.currentTarget).get("q")));
            }}
          >
            <input
              aria-label="Name or email"
              name="q"
              maxLength={100}
              placeholder="Name or email"
            />
            <button className="secondary">Search</button>
          </form>
          {!people.length && <p>No matching accounts</p>}
          {people.map((p) => (
            <Entry
              entry={p}
              key={p.id}
              me={me}
              refresh={() => location.reload()}
            />
          ))}
        </>
      )}
      {(offset > 0 || more) && (
        <div className="row">
          <button
            className="secondary"
            disabled={!offset}
            onClick={() => setOffset(offset - 20)}
          >
            Previous
          </button>
          <button
            className="secondary"
            disabled={!more}
            onClick={() => setOffset(offset + 20)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}
