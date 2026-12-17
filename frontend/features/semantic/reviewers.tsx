import { useEffect, useState } from "react";
import { BookOpenText, Search, Users } from "lucide-react";
import { api, message, type Account, type Domain, type List } from "@/lib/api";
import { IndexControl, useRecord, type IndexJob } from "./indexing";

type Work = {
  verification: "verified" | "self_reported";
  id: string;
  title: string;
  abstract: string;
  source: string;
  published: string | null;
  doi: string | null;
};
type Profile = {
  id: string;
  interests: string;
  expertise: string[];
  keywords: string[];
  domain_ids: string[];
  capacity: number;
  available: boolean;
  publications: Work[];
  revision: number;
  job: IndexJob<{ publications: number; profile: boolean }> | null;
};
const endpoint = "/reviewers/me";
const tags = (text: FormDataEntryValue | null) =>
  String(text ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

function Works({
  works,
  remove,
  verify,
  busy,
}: {
  works: Work[];
  verify?: (id: string, evidence: string) => void;
  busy?: boolean;
  remove?: (id: string) => void;
}) {
  const [confirm, setConfirm] = useState("");
  return (
    <div className="paper-stack">
      {works.map((w) => (
        <article key={w.id} className="source-section">
          <strong>{w.title}</strong>
          <p>
            {w.source} ·{" "}
            {w.verification === "verified"
              ? "Verified by editor"
              : "Self-reported"}
            {w.published && " · " + w.published}
          </p>
          {w.doi && <p>DOI {w.doi}</p>}
          {w.abstract && (
            <details>
              <summary>Publication abstract</summary>
              <p>{w.abstract}</p>
            </details>
          )}
          {verify && w.verification !== "verified" && (
            <details>
              <summary>Verify authorship</summary>
              <p>
                Check the author list and publication date against an
                independent source. A verified earlier work may support a
                recommendation.
              </p>
              <form
                className="paper-stack"
                onSubmit={(e) => {
                  e.preventDefault();
                  verify(
                    w.id,
                    String(new FormData(e.currentTarget).get("source")),
                  );
                }}
              >
                <label>
                  Verification source
                  <input required name="source" minLength={3} maxLength={500} />
                </label>
                <button className="secondary" disabled={busy}>
                  Confirm authorship
                </button>
              </form>
            </details>
          )}
          {remove &&
            (confirm === w.id ? (
              <div className="row">
                <button
                  className="secondary withdraw"
                  type="button"
                  onClick={() => remove(w.id)}
                >
                  Confirm removal
                </button>
                <button
                  className="text-button"
                  type="button"
                  onClick={() => setConfirm("")}
                >
                  Cancel
                </button>
              </div>
            ) : (
              <button
                type="button"
                className="text-button withdraw"
                onClick={() => setConfirm(w.id)}
              >
                Remove
              </button>
            ))}
        </article>
      ))}
    </div>
  );
}

export function Expertise({ me, domains }: { me: Account; domains: Domain[] }) {
  const { result: p, error, busy, update } = useRecord<Profile>(endpoint);
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState("");
  const locked =
    busy || p?.job?.status === "queued" || p?.job?.status === "running";
  const disabled = (name: string) => locked || !!(editing && editing !== name);
  function save(path: string, method: string, body: unknown, note: string) {
    if (!p) return;
    setNotice("");
    void update(async () => {
      await api(endpoint + path, method, body, me, p.revision);
      setEditing("");
      setNotice(note);
    });
  }
  const changed = (section: string) => {
    setNotice("");
    setEditing(section);
  };
  return (
    <div className="submissions">
      <div className="intro">
        <h1>My expertise</h1>
        <p>Describe the work you review and manage what editors can see.</p>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!p && !error && <p role="status">Loading expertise…</p>}
      {notice && (
        <p role="status" className="model-note">
          {notice}
        </p>
      )}
      {editing && (
        <p className="model-note">
          Save or discard these changes before editing another section.{" "}
          <button className="text-button" onClick={() => location.reload()}>
            Discard changes
          </button>
        </p>
      )}
      {p && (
        <div key={p.revision} className="submission-layout">
          <div className="paper-stack">
            <form
              className="panel"
              onChange={() => changed("expertise")}
              onSubmit={(e) => {
                e.preventDefault();
                const form = new FormData(e.currentTarget);
                save(
                  "",
                  "PATCH",
                  {
                    interests: form.get("interests"),
                    expertise: tags(form.get("expertise")),
                    keywords: tags(form.get("keywords")),
                    domain_ids: form.getAll("domain"),
                  },
                  "Expertise saved",
                );
              }}
            >
              <fieldset
                className="paper-stack"
                disabled={disabled("expertise")}
              >
                <h2>Research profile</h2>
                <label>
                  Research interests
                  <textarea
                    name="interests"
                    rows={4}
                    defaultValue={p.interests}
                    maxLength={3000}
                    placeholder="What research questions and methods do you work on?"
                  />
                </label>
                <label>
                  Expertise tags
                  <input
                    name="expertise"
                    defaultValue={p.expertise.join(", ")}
                    placeholder="Separate areas of expertise with commas"
                  />
                </label>
                <label>
                  Research keywords
                  <input
                    name="keywords"
                    defaultValue={p.keywords.join(", ")}
                    placeholder="Separate keywords with commas"
                  />
                </label>
                <h3>Research domains</h3>
                <div className="check-grid">
                  {domains.map((d) => (
                    <label key={d.id} className="choice">
                      <input
                        name="domain"
                        value={d.id}
                        type="checkbox"
                        defaultChecked={p.domain_ids.includes(d.id)}
                      />
                      {d.name}
                    </label>
                  ))}
                </div>
                <button
                  className="primary compact"
                  disabled={editing !== "expertise"}
                >
                  Save expertise
                </button>
              </fieldset>
            </form>
            <section className="panel paper-stack">
              <h2 className="row">
                <BookOpenText size={19} />
                Publications ({p.publications.length})
              </h2>
              <p>
                Enter only works and abstracts you have permission to share.
                Publication links remain unverified until checked.
              </p>
              <fieldset disabled={locked || !!editing}>
                <Works
                  works={p.publications}
                  remove={(id) =>
                    save(
                      "/publications/" + id,
                      "DELETE",
                      undefined,
                      "Publication removed",
                    )
                  }
                />
              </fieldset>
              <form
                onChange={() => changed("work")}
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  save(
                    "/publications",
                    "POST",
                    {
                      ...Object.fromEntries(f),
                      published: f.get("published") || null,
                    },
                    "Publication added",
                  );
                }}
              >
                <fieldset className="paper-stack" disabled={disabled("work")}>
                  <label>
                    Publication title
                    <input required name="title" maxLength={500} />
                  </label>
                  <div className="form-grid">
                    <label>
                      DOI (optional)
                      <input name="doi" maxLength={255} />
                    </label>
                    <label>
                      Published (optional)
                      <input type="date" name="published" />
                    </label>
                  </div>
                  <label>
                    Publication source
                    <input
                      name="source"
                      required
                      maxLength={300}
                      placeholder="Journal, conference or repository"
                    />
                  </label>
                  <label>
                    Abstract (optional)
                    <textarea name="abstract" rows={4} maxLength={10000} />
                  </label>
                  <button className="secondary">Add publication</button>
                </fieldset>
              </form>
            </section>
          </div>
          <div className="paper-stack">
            <form
              className="panel"
              onChange={() => changed("availability")}
              onSubmit={(e) => {
                e.preventDefault();
                const form = new FormData(e.currentTarget);
                save(
                  "/availability",
                  "PATCH",
                  {
                    available: form.has("available"),
                    capacity: Number(form.get("capacity")),
                  },
                  "Availability saved",
                );
              }}
            >
              <fieldset
                className="paper-stack"
                disabled={disabled("availability")}
              >
                <h2>Availability</h2>
                <span className="stage">
                  {p.available ? "Listed for editors" : "Private profile"}
                </span>
                <p>
                  When listed, editors see your name, research profile,
                  publications and capacity. Your account email stays private.
                  Add a current affiliation in your profile for direct conflict
                  checks.
                </p>
                <label className="choice">
                  <input
                    type="checkbox"
                    name="available"
                    defaultChecked={p.available}
                  />
                  List me in the editor directory
                </label>
                <label>
                  Maximum concurrent reviews
                  <input
                    type="number"
                    min="0"
                    max="100"
                    name="capacity"
                    required
                    defaultValue={p.capacity}
                  />
                </label>
                <button
                  className="secondary"
                  disabled={editing !== "availability"}
                >
                  Save availability
                </button>
              </fieldset>
            </form>
            <section className="panel paper-stack">
              <h2>Local search index</h2>
              <p>
                Encode your saved expertise and each publication separately.
                Changing the text clears the current index.
              </p>
              <IndexControl
                job={p.job}
                disabled={locked || !!editing}
                onStart={() => save("/index", "POST", undefined, "")}
              />
              {p.job?.report && (
                <p>
                  {p.job.report.profile
                    ? "Profile included"
                    : "No profile text"}{" "}
                  · {p.job.report.publications}{" "}
                  {p.job.report.publications === 1
                    ? "publication"
                    : "publications"}{" "}
                  indexed
                </p>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}

type Entry = {
  id: string;
  display_name: string;
  interests: string;
  capacity: number;
  tags: string[];
  publications: number;
};
export function Directory({ me }: { me: Account }) {
  const [data, setData] = useState<List<Entry>>();
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [detail, setDetail] = useState<Profile>();
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    api<List<Entry>>("/reviewers?q=" + encodeURIComponent(query))
      .then((page) => {
        if (live) {
          setData(page);
          setError("");
        }
      })
      .catch((e) => {
        if (live) setError(message(e));
      });
    return () => {
      live = false;
    };
  }, [query]);
  async function open(key: string) {
    if (detail?.id === key) {
      setDetail(undefined);
      return;
    }
    setBusy(true);
    setError("");
    try {
      setDetail(await api<Profile>("/reviewers/" + key));
    } catch (e) {
      setError(message(e));
      setDetail(undefined);
    } finally {
      setBusy(false);
    }
  }
  async function verify(id: string, evidence: string) {
    if (!detail || busy) return;
    setBusy(true);
    setError("");
    try {
      await api(
        "/reviewers/" + detail.id + "/publications/" + id + "/verify",
        "POST",
        { evidence },
        me,
      );
      setDetail(await api<Profile>("/reviewers/" + detail.id));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function next() {
    if (!data?.next_cursor) return;
    setBusy(true);
    try {
      const page = await api<List<Entry>>(
        "/reviewers?q=" +
          encodeURIComponent(query) +
          "&cursor=" +
          data.next_cursor,
      );
      setData({ ...page, items: [...data.items, ...page.items] });
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="submissions">
      <div className="intro">
        <h1>Reviewer directory</h1>
        <p>
          Browse reviewers who have opted in. Check expertise and potential
          conflicts before considering an invitation.
        </p>
      </div>
      <section className="panel paper-stack">
        <form
          className="query-line"
          onSubmit={(e) => {
            e.preventDefault();
            setQuery(String(new FormData(e.currentTarget).get("q")).trim());
            setDetail(undefined);
          }}
        >
          <input
            type="search"
            aria-label="Search reviewers"
            name="q"
            maxLength={120}
            placeholder="Name, expertise or domain"
          />
          <button disabled={busy} className="secondary">
            <Search size={16} />
            Search
          </button>
        </form>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {!data && !error && <p>Loading reviewers…</p>}
        {data?.items.length === 0 && (
          <div className="empty">
            <Users size={28} />
            <h2>
              {query ? "No matching reviewers" : "No available reviewers"}
            </h2>
          </div>
        )}
        {data?.items.map((r) => (
          <article key={r.id} className="source-section paper-stack">
            <div className="row between">
              <h2>{r.display_name}</h2>
              <span className="stage">Capacity · {r.capacity}</span>
            </div>
            {r.interests && <p>{r.interests}</p>}
            <div className="tags">
              {r.tags.map((t, i) => (
                <span key={i}>{t}</span>
              ))}
            </div>
            {r.publications > 0 ? (
              <button
                disabled={busy}
                className="text-button"
                aria-expanded={detail?.id === r.id}
                onClick={() => void open(r.id)}
              >
                {detail?.id === r.id ? "Hide" : "View"} publications (
                {r.publications})
              </button>
            ) : (
              <p>No publications listed</p>
            )}
            {detail?.id === r.id && (
              <Works
                works={detail.publications}
                busy={busy}
                verify={r.id === me.id ? undefined : verify}
              />
            )}
          </article>
        ))}
        {data?.next_cursor && (
          <button
            className="secondary"
            disabled={busy}
            onClick={() => void next()}
          >
            Load more
          </button>
        )}
      </section>
    </div>
  );
}
