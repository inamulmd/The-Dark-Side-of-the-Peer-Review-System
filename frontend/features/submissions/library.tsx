import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FileText, Plus, ChevronRight, ClipboardList } from "lucide-react";
import { api, message, type Account, type List } from "@/lib/api";
import { stamp, type Paper } from "./types";

export function LibraryView({ me }: { me: Account }) {
  const router = useRouter();
  const [list, setList] = useState<List<Paper>>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const author = me.active_role === "author";
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      api<List<Paper>>("/manuscripts?q=" + encodeURIComponent(query))
        .then((data) => {
          if (live) {
            setList(data);
            setError("");
          }
        })
        .catch((e) => {
          if (live) setError(message(e));
        });
    }, 180);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [query]);
  async function create() {
    setBusy(true);
    try {
      const item = await api<Paper>(
        "/manuscripts",
        "POST",
        {
          authors: [
            {
              name: me.display_name,
              email: me.email,
              affiliation: me.affiliations[0]?.name ?? "",
            },
          ],
          domain_ids: me.domain_ids,
        },
        me,
      );
      router.push("/manuscripts/" + item.id);
    } catch (e) {
      setBusy(false);
      setError(message(e));
    }
  }
  async function loadMore() {
    if (!list?.next_cursor) return;
    setBusy(true);
    try {
      const page = await api<List<Paper>>(
        "/manuscripts?cursor=" +
          list.next_cursor +
          "&q=" +
          encodeURIComponent(query),
      );
      setList({ ...page, items: [...list.items, ...page.items] });
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="submissions">
      <div className="intro row between">
        <div>
          <h1>{author ? "My manuscripts" : "Assigned manuscripts"}</h1>
          <p>
            {author
              ? "Prepare a draft, upload a PDF and track its progress."
              : "Screen submissions and check the extracted text against the original."}
          </p>
        </div>
        {author && (
          <button className="primary compact" onClick={create} disabled={busy}>
            <Plus size={17} />
            New manuscript
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <section className="panel paper-stack">
        <input
          type="search"
          aria-label="Search by title"
          placeholder="Search by title"
          disabled={busy}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {!list && !error && <p role="status">Loading manuscripts…</p>}
        {list?.items.length === 0 && (
          <div className="empty">
            <FileText size={32} />
            <h2>
              {query
                ? "No matching titles"
                : author
                  ? "No manuscripts yet"
                  : "No assignments yet"}
            </h2>
            <p>
              {query
                ? "Try another search."
                : author
                  ? "Create your first draft to get started."
                  : "Your assigned submissions will appear here."}
            </p>
          </div>
        )}
        {list?.items.map((p) => (
          <Link key={p.id} className="paper-row" href={"/manuscripts/" + p.id}>
            <FileText size={21} />
            <div>
              <strong>{p.metadata.title || "Untitled manuscript"}</strong>
              <p>
                Version {p.number} · Updated {stamp(p.updated_at)}
              </p>
            </div>
            <span className="stage">{p.state}</span>
            <ChevronRight size={18} />
          </Link>
        ))}
        {list?.next_cursor && (
          <button className="secondary" onClick={loadMore} disabled={busy}>
            Load more
          </button>
        )}
      </section>
    </div>
  );
}

type Queue = List<{
  id: string;
  editor_id: string | null;
  revision: number;
  received: string;
  state: string;
}> & { editors: { id: string; display_name: string }[] };

export function Routing({ me }: { me: Account }) {
  const [data, setData] = useState<Queue>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let live = true;
    api<Queue>("/admin/routing")
      .then((result) => {
        if (live) setData(result);
      })
      .catch((e) => {
        if (live) setError(message(e));
      });
    return () => {
      live = false;
    };
  }, [refresh]);
  async function assign(
    row: Queue["items"][number],
    editor: FormDataEntryValue | null,
  ) {
    setBusy(true);
    setError("");
    try {
      await api(
        "/admin/route",
        "POST",
        { manuscript_id: row.id, editor_id: editor },
        me,
        row.revision,
      );
      setRefresh((n) => n + 1);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="submissions">
      <div className="intro">
        <h1>Editor routing</h1>
        <p>
          Assign an eligible handling editor by submission ID. Manuscript
          content stays private.
        </p>
      </div>
      <section className="panel paper-stack">
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {!data && !error && <p>Loading submissions…</p>}
        {data?.items.length === 0 && (
          <div className="empty">
            <ClipboardList />
            <h2>No submissions to route</h2>
          </div>
        )}
        {!!data?.items.length && !data.editors.length && (
          <p>
            Grant editor access to another verified account in{" "}
            <Link href="/users">User access</Link> first.
          </p>
        )}
        {data?.items.map((row) => (
          <form
            key={row.id + row.revision}
            className="routing-row"
            onSubmit={(e) => {
              e.preventDefault();
              void assign(row, new FormData(e.currentTarget).get("editor"));
            }}
          >
            <div>
              <strong>{row.id}</strong>
              <p>
                {row.state} · {stamp(row.received)}
              </p>
            </div>
            <label>
              Handling editor
              <select name="editor" required defaultValue={row.editor_id ?? ""}>
                <option value="">Choose an editor</option>
                {data.editors.map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.display_name} · {e.id.slice(0, 8)}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="secondary"
              disabled={
                busy || row.state === "Processing" || !data.editors.length
              }
            >
              {row.editor_id ? "Reassign" : "Assign"}
            </button>
          </form>
        ))}
      </section>
    </div>
  );
}
