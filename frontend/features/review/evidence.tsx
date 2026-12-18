import { useState } from "react";
import { ExternalLink, Search, BookOpenText } from "lucide-react";
import { api, message, type Account } from "@/lib/api";
import { documentUrl } from "@/features/submissions/types";
import { type Review, type Passage } from "./types";

type PagePart = {
  section: string;
  text: string;
  start: number | null;
  end: number | null;
};
function Context({ row }: { row: Passage }) {
  const [parts, setParts] = useState<PagePart[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function view() {
    if (parts) {
      setParts(undefined);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const page = await api<{
        page: number;
        version_id: string;
        parts: PagePart[];
      }>("/review-chunks/" + row.chunk_id + "/page");
      if (
        page.version_id !== row.version_id ||
        page.page !== row.page ||
        !page.parts.some(
          (p) =>
            p.start !== null &&
            p.end !== null &&
            Array.from(p.text).slice(p.start, p.end).join("") === row.quote,
        )
      ) {
        setError("Citation changed. Refresh your search.");
        return;
      }
      setParts(page.parts);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <button
        className="text-button"
        type="button"
        onClick={view}
        aria-expanded={!!parts}
        disabled={busy}
      >
        {parts ? "Hide page text" : "Highlight on page " + row.page}
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {parts && (
        <div className="review-context">
          <strong>Extracted page {row.page}</strong>
          {parts.map((part, i) => {
            const text = Array.from(part.text);
            return (
              <div key={i}>
                <p>{part.section}</p>
                {part.start === null || part.end === null ? (
                  part.text
                ) : (
                  <>
                    {text.slice(0, part.start).join("")}
                    <mark>{text.slice(part.start, part.end).join("")}</mark>
                    {text.slice(part.end).join("")}
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
export function Citation({
  row,
  attach,
}: {
  row: Passage;
  attach?: (p: Passage) => void;
}) {
  return (
    <div className="review-citation">
      <div className="row between">
        <strong>{row.section}</strong>
        <a
          href={documentUrl(row.version_id) + "#page=" + row.page}
          target="_blank"
          rel="noreferrer"
        >
          Open page {row.page} <ExternalLink size={14} />
        </a>
      </div>
      <blockquote>{row.quote}</blockquote>
      <Context key={row.chunk_id} row={row} />
      <p>
        Characters {row.start_at + 1}–{row.end_at}
        {row.dense && " · Semantic rank " + row.dense}
        {row.lexical && " · Keyword rank " + row.lexical}
      </p>
      {row.clipped && <p>Search covers the indexed portion only.</p>}
      {attach && (
        <button
          className="text-button"
          type="button"
          onClick={() => attach(row)}
        >
          Add observation about this passage
        </button>
      )}
    </div>
  );
}

export function Evidence({
  item,
  me,
  attach,
}: {
  item: Review;
  me: Account;
  attach: (p: Passage) => void;
}) {
  const [rows, setRows] = useState<Passage[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function search(f: FormData) {
    setBusy(true);
    setError("");
    setRows(undefined);
    try {
      const data = await api<{ items: Passage[] }>(
        "/assignments/" + item.assignment_id + "/evidence",
        "POST",
        { q: f.get("q"), section: f.get("section") || undefined },
        me,
      );
      setRows(data.items);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="paper-stack" aria-label="Manuscript evidence">
      <h3>
        <BookOpenText size={19} /> Manuscript evidence
      </h3>
      <form
        className="paper-stack"
        onSubmit={(e) => {
          e.preventDefault();
          void search(new FormData(e.currentTarget));
        }}
      >
        <label>
          Find a passage
          <input
            name="q"
            placeholder="e.g. train and test split"
            required
            maxLength={500}
          />
        </label>
        <label>
          Section
          <select name="section">
            <option value="">All indexed sections</option>
            {item.sections.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <button className="secondary" disabled={busy}>
          <Search size={16} /> {busy ? "Searching…" : "Search evidence"}
        </button>
      </form>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {rows?.length === 0 && (
        <p role="status">No indexed passage found. Check the original PDF.</p>
      )}
      {rows?.map((row) => (
        <Citation key={row.chunk_id} row={row} attach={attach} />
      ))}
    </section>
  );
}
