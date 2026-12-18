import { useEffect, useState } from "react";
import { ExternalLink, MailOpen } from "lucide-react";
import { ReviewPanel } from "@/features/review/workspace";
import { api, message, type Account } from "@/lib/api";
import { stamp, documentUrl } from "@/features/submissions/types";

export type Offer = {
  mode: string;
  id: string;
  version_id: string;
  title: string;
  abstract: string;
  reviewer_name: string | null;
  state: string;
  expires: string;
  deadline: string;
  reason: string | null;
  accepted_at: string | null;
};
export const openOffer = (o: Offer) =>
  ["pending", "accepted"].includes(o.state);

export function Invitations({ me }: { me: Account }) {
  const [rows, setRows] = useState<Offer[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    api<{ items: Offer[] }>("/invitations")
      .then((result) => {
        if (live) setRows(result.items);
      })
      .catch((err) => {
        if (live) setError(message(err));
      });
    const refresh = () => setTick((i) => i + 1);
    const timer = setInterval(refresh, 30000);
    window.addEventListener("focus", refresh);
    return () => {
      live = false;
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [tick]);
  async function reply(o: Offer, action: string, fields?: FormData) {
    setBusy(true);
    setError("");
    const reason = fields?.get("reason") || undefined;
    try {
      const changed = await (o.state === "accepted"
        ? api<Offer>(
            "/assignments/" + o.id + "/declare-conflict",
            "POST",
            { reason },
            me,
          )
        : api<Offer>(
            "/invitations/" + o.id + "/respond",
            "POST",
            {
              action,
              reason,
              conflict_attestation: fields?.has("attest") ?? false,
              open_consent: fields?.has("consent") ?? false,
            },
            me,
          ));
      setRows((previous) =>
        previous?.map((x) => (x.id === o.id ? changed : x)),
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setTick((i) => i + 1);
      setBusy(false);
    }
  }
  return (
    <div className="submissions paper-stack">
      <div className="intro">
        <h1>Review invitations</h1>
        <p>
          Check your availability and disclose any conflict. Accepting a
          single-blind review gives you access to the submitted PDF.
        </p>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!rows && !error && <p role="status">Loading invitations…</p>}
      {rows?.length === 0 && (
        <div className="panel empty">
          <MailOpen size={26} />
          <h2>No invitations yet</h2>
        </div>
      )}
      {rows?.map((o) => (
        <article key={o.id} className="panel paper-stack">
          <div className="row between">
            <h2>{o.title}</h2>
            <span className="stage">{o.state}</span>
          </div>
          {openOffer(o) && <p>{o.abstract}</p>}
          <p>
            {o.mode === "open"
              ? "Open review"
              : o.mode === "double_blind"
                ? "Double-blind review · verified text copy"
                : "Single-blind review"}
          </p>
          <div>
            {o.state === "pending" && <p>Respond by {stamp(o.expires)}</p>}
            <p>Review deadline · {stamp(o.deadline)}</p>
            {o.reason && <p>{o.reason}</p>}
          </div>
          {o.state === "pending" && (
            <form
              className="paper-stack"
              onSubmit={(e) => {
                e.preventDefault();
                void reply(o, "accept", new FormData(e.currentTarget));
              }}
            >
              <label className="choice">
                <input name="attest" type="checkbox" required />I have checked
                for conflicts and know of none.
              </label>
              {o.mode === "open" && (
                <label className="choice">
                  <input name="consent" type="checkbox" required />I agree to
                  show my name to the author with released feedback.
                </label>
              )}
              <div className="row">
                <button className="primary compact" disabled={busy}>
                  Accept invitation
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={busy}
                  onClick={() => void reply(o, "decline")}
                >
                  Decline invitation
                </button>
              </div>
            </form>
          )}
          {o.state === "accepted" && (
            <div className="row">
              <a
                className="secondary"
                href={documentUrl(o.version_id)}
                target="_blank"
                rel="noreferrer"
              >
                Open assigned PDF <ExternalLink size={15} />
              </a>
            </div>
          )}
          {["accepted", "completed"].includes(o.state) && (
            <ReviewPanel
              id={o.id}
              me={me}
              completed={o.state === "completed"}
              refresh={() => setTick((i) => i + 1)}
            />
          )}
          {openOffer(o) && (
            <details>
              <summary>Declare a conflict</summary>
              <p>
                This ends the invitation or assignment and alerts the editor.
              </p>
              <form
                className="paper-stack"
                onSubmit={(e) => {
                  e.preventDefault();
                  void reply(o, "conflict", new FormData(e.currentTarget));
                }}
              >
                <label>
                  Conflict details
                  <textarea
                    name="reason"
                    required
                    minLength={3}
                    maxLength={1000}
                  />
                </label>
                <button className="secondary" disabled={busy}>
                  Report conflict and release slot
                </button>
              </form>
            </details>
          )}
        </article>
      ))}
    </div>
  );
}
