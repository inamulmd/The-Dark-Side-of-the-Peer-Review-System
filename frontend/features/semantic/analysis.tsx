import { useState } from "react";
import { Search, ExternalLink } from "lucide-react";
import { api, message, type Account } from "@/lib/api";
import { documentUrl, type Paper } from "@/features/submissions/types";
import { IndexControl, useRecord, type IndexJob } from "./indexing";
import { Shortlist } from "@/features/matching/shortlist";
import { Comparison } from "@/features/screening/comparison";
import { Screening } from "@/features/screening/editor";

type Report = {
  chunks: number;
  pages: number;
  truncated: boolean;
  threshold: number;
  keywords: { phrase: string; weight: number; page: number; section: string }[];
  domains: { domain: string; cosine: number; prototype: string }[];
  highlights: { label: string; page: number; text: string }[];
};
type Passage = {
  id: string;
  page: number;
  section: string;
  quote: string;
  cosine: number;
  start_at: number;
  end_at: number;
};

function EvidenceSearch({ version, user }: { version: string; user: Account }) {
  const [results, setResults] = useState<Passage[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function search(q: string) {
    setBusy(true);
    setError("");
    setResults(undefined);
    try {
      const response = await api<{ items: Passage[] }>(
        "/versions/" + version + "/evidence",
        "POST",
        { q },
        user,
      );
      setResults(response.items);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="paper-stack">
      <div>
        <h3>Search this version</h3>
        <p>
          Compare a question or phrase with indexed passages. Higher cosine
          similarity means closer wording or meaning.
        </p>
      </div>
      <form
        className="query-line"
        onSubmit={(e) => {
          e.preventDefault();
          void search(String(new FormData(e.currentTarget).get("q")));
        }}
      >
        <input
          type="search"
          name="q"
          aria-label="Search this version"
          placeholder="Enter a question or phrase"
          maxLength={500}
          required
        />
        <button className="secondary" disabled={busy}>
          <Search size={16} />
          Search passages
        </button>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {busy && <p role="status">Searching this version…</p>}
      {results && (
        <p role="status">
          {results.length} closest{" "}
          {results.length === 1 ? "passage" : "passages"}
        </p>
      )}
      {results?.map((r) => (
        <article key={r.id} className="source-section">
          <div className="row between">
            <a
              href={documentUrl(version) + "#page=" + r.page}
              target="_blank"
              rel="noreferrer"
            >
              {r.section} · Page {r.page} <ExternalLink size={13} />
            </a>
            <span className="stage">Cosine {r.cosine.toFixed(3)}</span>
          </div>
          <blockquote className="source-text">{r.quote}</blockquote>
          <p>
            Section character range [{r.start_at}, {r.end_at})
          </p>
        </article>
      ))}
    </div>
  );
}

export function Analysis({
  paper,
  extraction,
  me,
}: {
  paper: Paper;
  extraction: string;
  me: Account;
}) {
  const { result, error, busy, update } = useRecord<{
    job: IndexJob<Report> | null;
  }>("/versions/" + paper.version_id + "/analysis");
  const report = result?.job?.report;
  const pageLink = (p: number) => documentUrl(paper.version_id) + "#page=" + p;
  return (
    <section className="panel paper-stack">
      <div>
        <h2>Topics and evidence</h2>
        <p>
          Index this version with the local English encoder. Inspect keywords,
          suggested domains and source passages before using them.
        </p>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {result && (
        <IndexControl
          job={result.job}
          disabled={busy}
          onStart={() =>
            void update(() =>
              api(
                "/ai/manuscripts/" + paper.id + "/analyze",
                "POST",
                { version_id: paper.version_id, extraction_id: extraction },
                me,
                paper.revision,
              ),
            )
          }
        />
      )}
      {result && !report && (
        <>
          <Screening paper={paper} me={me} />
          <Comparison paper={paper} me={me} indexed={false} />
        </>
      )}
      {report && (
        <>
          <p>
            {report.chunks} indexed{" "}
            {report.chunks === 1 ? "passage" : "passages"} on {report.pages}{" "}
            {report.pages === 1 ? "page" : "pages"}. References are excluded.
          </p>
          {report.truncated && (
            <p className="quality">
              Partial coverage. Only the first {report.chunks} passages fit the
              local processing limit.
            </p>
          )}
          <Shortlist paper={paper} me={me} key={result?.job?.id} />
          <Comparison
            paper={paper}
            me={me}
            key={"compare-" + result?.job?.id}
          />
          <EvidenceSearch version={paper.version_id} user={me} />
          <div className="source-section">
            <h3>Suggested domains</h3>
            <p>
              Compared with 12 topic descriptions. The provisional cosine
              threshold is {report.threshold}. These suggestions need human
              review.
            </p>
            {!report.domains.length && (
              <p className="quality">No domain cleared the threshold.</p>
            )}
            {report.domains.map((d) => (
              <details className="topic-row" key={d.domain}>
                <summary>
                  {d.domain} · {d.cosine.toFixed(3)}
                </summary>
                <p>Compared with “{d.prototype}”</p>
              </details>
            ))}
          </div>
          <div className="source-section">
            <h3>Keywords by passage weight</h3>
            <p>
              TF-IDF uses only this version. Select a phrase to check its first
              source page.
            </p>
            <div className="phrase-list">
              {report.keywords.map((k) => (
                <a
                  key={k.phrase}
                  target="_blank"
                  rel="noreferrer"
                  href={pageLink(k.page)}
                  title={k.section + " · TF-IDF " + k.weight}
                >
                  {k.phrase} · p. {k.page}
                </a>
              ))}
            </div>
          </div>
          {report.highlights.length > 0 && (
            <div className="source-section">
              <h3>Possible evidence</h3>
              <p>
                Rule-based sentence matches. Verify each label against the
                paper.
              </p>
              {report.highlights.map((h) => (
                <article key={h.label} className="topic-row">
                  <a href={pageLink(h.page)} target="_blank" rel="noreferrer">
                    {h.label} · Page {h.page}
                  </a>
                  <blockquote>{h.text}</blockquote>
                </article>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}
