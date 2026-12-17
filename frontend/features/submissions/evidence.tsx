import { useState } from "react";
import { ExternalLink } from "lucide-react";
import { documentUrl, stamp, type Evidence } from "./types";

type Props = {
  result: Evidence;
  version: string;
  author: boolean;
  disabled: boolean;
  onCorrect: (data: FormData) => void;
};
export function EvidenceView({
  result,
  version,
  author,
  disabled,
  onCorrect,
}: Props) {
  const [page, setPage] = useState(1);
  const { flags, pages, sections, metadata } = result.evidence;
  const current = pages[page - 1];
  return (
    <section className="panel paper-stack">
      <div>
        <h2>Extracted text</h2>
        <p>
          {result.method} · {pages.length}{" "}
          {pages.length === 1 ? "page" : "pages"}
        </p>
      </div>
      {flags.length > 0 && (
        <div className="quality">
          {flags.map((flag) => (
            <p key={flag}>{flag}</p>
          ))}
        </div>
      )}
      <div className="row between">
        <label>
          Source page
          <select
            value={page}
            onChange={(e) => setPage(Number(e.target.value))}
          >
            {pages.map((p) => (
              <option key={p.page} value={p.page}>
                Page {p.page}
              </option>
            ))}
          </select>
        </label>
        <a
          className="secondary"
          target="_blank"
          rel="noreferrer"
          href={documentUrl(version) + "#page=" + page}
        >
          Check original <ExternalLink size={15} />
        </a>
      </div>
      <p>
        {current.characters} characters ·{" "}
        {current.columns === 2 ? "Two columns" : "One column"} ·{" "}
        {current.tables.length} detected{" "}
        {current.tables.length === 1 ? "table" : "tables"}
      </p>
      {sections
        .filter((s) => s.page === page)
        .map((s, i) => (
          <div className="source-section" key={i}>
            <h3>{s.heading || s.name}</h3>
            <p className="source-text">{s.text}</p>
            <details>
              <summary>Line coordinates ({s.boxes.length})</summary>
              <p>
                Left, top, right and bottom in PDF points from the top left.
              </p>
              {s.boxes.map((b, i) => (
                <code key={i}>{b.join(", ")}</code>
              ))}
            </details>
          </div>
        ))}
      {current.captions.length > 0 && (
        <details>
          <summary>Detected captions ({current.captions.length})</summary>
          {current.captions.map((c, i) => (
            <p key={i}>{c.text}</p>
          ))}
        </details>
      )}
      {current.tables.map((t, i) => (
        <div key={i} className="table-preview">
          <table>
            <caption>Detected table {i + 1}</caption>
            <tbody>
              {t.cells.map((row, j) => (
                <tr key={j}>
                  {row.map((cell, k) => (
                    <td key={k}>{cell}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      <h2>Extracted metadata</h2>
      <p>
        Author suggestions require editor approval. Corrections preserve the
        submitted record and original extraction.
      </p>
      {["title", "byline", "abstract", "keywords"].map((field) => (
        <div key={field}>
          <h3 className="field-title">{field}</h3>
          <p className="source-text">
            {result.effective_metadata[field] || "Not detected"}
          </p>
          {result.effective_metadata[field] !== metadata[field] && (
            <details>
              <summary>Original extraction</summary>
              <p>{metadata[field] || "Not detected"}</p>
            </details>
          )}
        </div>
      ))}
      {result.corrections.map((c) => (
        <div key={c.id} className="contributor">
          <strong>
            {c.role === "author" ? "Author suggested" : "Editor applied"} ·{" "}
            {c.field}
          </strong>
          <p>{c.replacement}</p>
          <p>
            {c.reason} · {stamp(c.created_at)}
          </p>
          {!author &&
            c.role === "author" &&
            result.effective_metadata[c.field] !== c.replacement && (
              <button
                className="secondary"
                disabled={disabled}
                onClick={() => {
                  const form = new FormData();
                  form.set("field", c.field);
                  form.set("replacement", c.replacement);
                  form.set("reason", "Verified author suggestion " + c.id);
                  onCorrect(form);
                }}
              >
                Approve suggestion
              </button>
            )}
        </div>
      ))}
      <details>
        <summary>
          {author ? "Suggest a correction" : "Correct extracted metadata"}
        </summary>
        <form
          className="paper-stack"
          onSubmit={(e) => {
            e.preventDefault();
            onCorrect(new FormData(e.currentTarget));
          }}
        >
          <label>
            Field
            <select name="field">
              <option value="title">Title</option>
              <option value="byline">Byline</option>
              <option value="abstract">Abstract</option>
              <option value="keywords">Keywords</option>
            </select>
          </label>
          <label>
            Replacement
            <textarea name="replacement" required maxLength={10000} />
          </label>
          <label>
            Reason
            <input name="reason" required maxLength={1000} />
          </label>
          <button className="secondary" disabled={disabled}>
            {author ? "Send suggestion" : "Apply correction"}
          </button>
        </form>
      </details>
    </section>
  );
}
