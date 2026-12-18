import { useState } from "react";
import { api, message, type Account } from "@/lib/api";
import { stamp } from "@/features/submissions/types";
import { type Review, names, label } from "./types";

export function Summary({ item }: { item: Review }) {
  return (
    <div className="paper-stack reviewed">
      <div className="row between">
        <h3>
          {item.invalidated_at ? "Invalidated review" : "Submitted review"}
        </h3>
        {item.submitted_at && (
          <span className="stage">{stamp(item.submitted_at)}</span>
        )}
      </div>
      {item.invalidated_at && (
        <p className="error">
          A conflict was declared. Exclude this review from evaluation.
        </p>
      )}
      <div>
        <strong>Recommendation · {label(item.recommendation ?? "")}</strong>
        <p>{item.summary}</p>
      </div>
      <dl className="review-scores">
        {Object.entries(names).map(([k, n]) => (
          <div key={k}>
            <dt>{n}</dt>
            <dd>{item.scores[k]} / 5</dd>
          </div>
        ))}
      </dl>
      {item.comments.map((note, i) => (
        <div key={i}>
          <strong>
            {label(note.category)} ·{" "}
            {note.audience === "editor" ? "Editor only" : "For authors"}
          </strong>
          <p>{note.body}</p>
        </div>
      ))}
      {item.incorporated.map((body, i) => (
        <div key={i}>
          <strong>Approved feedback for authors</strong>
          <p>{body}</p>
        </div>
      ))}
      {item.private_note && (
        <div>
          <strong>Confidential note for editor</strong>
          <p>{item.private_note}</p>
        </div>
      )}
    </div>
  );
}

export function History({
  id,
  me,
  refresh,
}: {
  id: string;
  me?: Account;
  refresh?: () => void;
}) {
  const [item, setItem] = useState<Review>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function show() {
    if (item) {
      setItem(undefined);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const { items } = await api<{ items: Review[] }>(
        "/reviews?assignment_id=" + id,
      );
      if (!items[0]) {
        setError("No submitted review for this assignment.");
        return;
      }
      setItem(items[0]);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function report(reason: string) {
    if (!item || !me) return;
    setBusy(true);
    setError("");
    try {
      await api(
        "/reviews/" + item.id + "/declare-conflict",
        "POST",
        { reason },
        me,
        item.revision,
      );
      setItem(undefined);
      refresh?.();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="paper-stack">
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={show}
        aria-expanded={!!item}
      >
        {item ? "Close review" : "View submitted review"}
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {item && <Summary item={item} />}
      {item && me && !item.invalidated_at && (
        <details>
          <summary>Declare a conflict</summary>
          <form
            className="paper-stack"
            onSubmit={(e) => {
              e.preventDefault();
              void report(String(new FormData(e.currentTarget).get("reason")));
            }}
          >
            <label>
              Conflict details
              <textarea name="reason" minLength={3} maxLength={1000} required />
            </label>
            <p>This invalidates your submitted review and alerts the editor.</p>
            <button className="secondary" disabled={busy}>
              Report conflict and invalidate review
            </button>
          </form>
        </details>
      )}
    </div>
  );
}
