import { useState, useEffect } from "react";
import { Download, TextSearch } from "lucide-react";
import { api, ApiError, message, type Account } from "@/lib/api";
import { documentUrl, type Paper } from "@/features/submissions/types";

type Source = {
  id: string;
  title: string;
  source: string;
  section: string;
  page: number;
  passage: string;
  rights: string;
};
type Spans = [number, number][];
type Pair = {
  target: {
    page: number;
    section: string;
    quote: string;
    start_at: number;
    end_at: number;
  };
  source: Source;
  target_spans: Spans;
  source_spans: Spans;
  kind: string;
  jaccard: number;
  tfidf: number;
  semantic: number;
  cited: boolean;
  quoted: boolean;
};
type Report = {
  id: string;
  items: Pair[];
  pairs: number;
  chunks: number;
  covered: number;
  body: number;
  documents: number;
  excerpts: number;
  references_skipped: number;
  truncated: boolean;
  note: string;
};

function Highlight({ value, spans }: { value: string; spans: Spans }) {
  const chars = Array.from(value);
  return (
    <blockquote>
      {spans.map(([a, b], i) => (
        <span key={a}>
          {chars.slice(i ? spans[i - 1][1] : 0, a).join("")}
          <mark>{chars.slice(a, b).join("")}</mark>
        </span>
      ))}
      {chars.slice(spans.at(-1)?.[1] ?? 0).join("")}
    </blockquote>
  );
}
function Pairs({ result, version }: { result: Report; version: string }) {
  const [section, setSection] = useState("");
  const options = Array.from(
    new Set(result.items.map((m) => m.target.section)),
  );
  return (
    <div className="paper-stack">
      <div className="model-note">
        <strong>
          {result.pairs} passage {result.pairs === 1 ? "pair" : "pairs"} flagged
          for review
        </strong>
        <p>
          Compared {result.chunks} manuscript{" "}
          {result.chunks === 1 ? "passage" : "passages"} with {result.excerpts}{" "}
          {result.excerpts === 1 ? "excerpt" : "excerpts"} from{" "}
          {result.documents} source{" "}
          {result.documents === 1 ? "document" : "documents"}. Excluded{" "}
          {result.references_skipped} reference{" "}
          {result.references_skipped === 1 ? "section" : "sections"}.
        </p>
        <p>
          Shared five-word sequences cover {result.covered} of {result.body}{" "}
          body characters (
          {((100 * result.covered) / Math.max(result.body, 1)).toFixed(1)}%).
        </p>
        {result.truncated && (
          <p>Partial index. Only the indexed portion was searched.</p>
        )}
        <p>{result.note}</p>
        <a
          className="row"
          href={
            "/api/v1/editor/versions/" + version + "/similarity?download=true"
          }
          download
        >
          <Download size={15} />
          Download comparison report
        </a>
      </div>
      {result.pairs > result.items.length && (
        <p>
          Showing the first {result.items.length} passage pairs by combined
          rank.
        </p>
      )}
      {options.length > 1 && (
        <label>
          Manuscript section
          <select value={section} onChange={(e) => setSection(e.target.value)}>
            <option value="">All sections</option>
            {options.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
      )}
      {result.items
        .filter((r) => !section || r.target.section === section)
        .map((r, i) => (
          <article className="source-section" key={i}>
            <div className="row between">
              <strong>{r.kind}</strong>
              <span className="stage">Semantic {r.semantic.toFixed(3)}</span>
            </div>
            <p>
              Five-word Jaccard {r.jaccard.toFixed(3)} · TF-IDF{" "}
              {r.tfidf.toFixed(3)}
            </p>
            <h4>
              <a
                href={documentUrl(version) + "#page=" + r.target.page}
                target="_blank"
                rel="noreferrer"
              >
                Manuscript · {r.target.section} · p. {r.target.page}
              </a>
            </h4>
            <Highlight value={r.target.quote} spans={r.target_spans} />
            <p>
              Section offsets [{r.target.start_at}, {r.target.end_at}){" "}
              {r.quoted && " · Possible quotation"}{" "}
              {r.cited && " · Possible citation"}
            </p>
            <h4>
              {r.source.title} · {r.source.section} · p. {r.source.page}
            </h4>
            <Highlight value={r.source.passage} spans={r.source_spans} />
            <p>{r.source.source}</p>
          </article>
        ))}
    </div>
  );
}

export function Comparison({
  paper,
  me,
  indexed = true,
}: {
  paper: Paper;
  me: Account;
  indexed?: boolean;
}) {
  const base = "/editor/versions/" + paper.version_id;
  const [sources, setSources] = useState<Source[]>();
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([
      api<{ items: Source[] }>(base + "/sources"),
      !indexed
        ? undefined
        : api<Report>(base + "/similarity").catch((e) => {
            if (e instanceof ApiError && e.status === 404) return undefined;
            throw e;
          }),
    ])
      .then(([data, r]) => {
        if (live) {
          setSources(data.items);
          setReport(r);
          setBusy(false);
        }
      })
      .catch((e) => {
        if (live) {
          setError(message(e));
          setBusy(false);
          setReport(undefined);
        }
      });
    return () => {
      live = false;
    };
  }, [base, tick, indexed]);
  async function change(form?: HTMLFormElement, key?: string) {
    setError("");
    setBusy(true);
    try {
      if (form) {
        const data = Object.fromEntries(new FormData(form));
        await api(
          base + "/sources",
          "POST",
          { ...data, page: Number(data.page), authorized: !!data.authorized },
          me,
        );
        form.reset();
      } else if (key)
        await api(base + "/sources/" + key, "DELETE", undefined, me);
      setReport(undefined);
      setTick((n) => n + 1);
    } catch (e) {
      setBusy(false);
      setError(message(e));
    }
  }
  async function compare() {
    setBusy(true);
    setError("");
    setReport(undefined);
    try {
      setReport(
        await api<Report>(
          "/ai/manuscripts/" + paper.id + "/check-similarity",
          "POST",
          { version_id: paper.version_id },
          me,
        ),
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="paper-stack screening" aria-label="Passage comparison">
      <div>
        <h2 className="row">
          <TextSearch size={18} />
          Passage comparison
        </h2>
        <p>
          Compare the indexed text with excerpts you have permission to use
          here. Other submissions are never searched. Highlights show shared
          sequences of at least five words.
        </p>
      </div>
      <details>
        <summary>Add an authorized excerpt</summary>
        <form
          className="paper-stack"
          onSubmit={(e) => {
            e.preventDefault();
            void change(e.currentTarget);
          }}
        >
          <label>
            Source title
            <input name="title" required minLength={2} maxLength={500} />
          </label>
          <label>
            Source reference
            <input name="source" required minLength={3} maxLength={500} />
          </label>
          <div className="form-grid">
            <label>
              Source section
              <input name="section" required maxLength={120} />
            </label>
            <label>
              Source page
              <input name="page" type="number" required min={1} max={100000} />
            </label>
          </div>
          <label>
            Source passage
            <textarea name="passage" required minLength={15} maxLength={2400} />
          </label>
          <label>
            Permission or license
            <input name="rights" required minLength={3} maxLength={500} />
          </label>
          <label className="choice">
            <input type="checkbox" required name="authorized" />I can store,
            compare and export this excerpt from a separate work for this
            submission.
          </label>
          <button className="secondary" disabled={busy}>
            Save excerpt
          </button>
        </form>
      </details>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {sources?.length === 0 && (
        <p>Comparison unavailable until an authorized source is added.</p>
      )}
      {sources?.map((s) => (
        <details key={s.id} className="topic-row">
          <summary>
            {s.title} · p. {s.page}
          </summary>
          <p>
            {s.section} · {s.source} · {s.rights}
          </p>
          <blockquote>{s.passage}</blockquote>
          <button
            className="text-button"
            disabled={busy}
            onClick={() => void change(undefined, s.id)}
          >
            Revoke source permission
          </button>
        </details>
      ))}
      {!indexed && !!sources?.length && (
        <p>Build the current search index to compare passages.</p>
      )}
      {indexed && !!sources?.length && (
        <button
          className="primary compact"
          disabled={busy}
          onClick={() => void compare()}
        >
          Compare passages
        </button>
      )}
      {busy && <p role="status">Updating comparison…</p>}
      {report && !busy && (
        <Pairs result={report} version={paper.version_id} key={report.id} />
      )}
    </section>
  );
}
