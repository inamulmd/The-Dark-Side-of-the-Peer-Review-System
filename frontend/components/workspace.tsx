"use client";
import Link from "next/link";
import { Analytics } from "@/features/editorial/analytics";
import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  Bell,
  Building2,
  ChevronRight,
  CircleUserRound,
  Inbox,
  FileText,
  Route,
  LayoutDashboard,
  BookOpenText,
  ContactRound,
  Library,
  ListChecks,
  LogOut,
  Menu,
  Monitor,
  Users,
  X,
} from "lucide-react";
import {
  api,
  ApiError,
  initials,
  message,
  roleLabels,
  type Account,
  type Domain,
  type List,
  type Notice,
  type Counts,
} from "@/lib/api";
import { Brand } from "./brand";
import Profile from "./profile";
import Governance from "./governance";
import { LibraryView, Routing } from "@/features/submissions/library";
import Submission from "@/features/submissions/submission";
import { Expertise, Directory } from "@/features/semantic/reviewers";
import { Invitations } from "@/features/screening/invitations";

const navigation = [
  ["dashboard", "Overview", LayoutDashboard],
  ["manuscripts", "Manuscripts", FileText],
  ["routing", "Editor routing", Route],
  ["expertise", "My expertise", BookOpenText],
  ["invitations", "Review invitations", ListChecks],
  ["reviewers", "Reviewer directory", ContactRound],
  ["profile", "My profile", CircleUserRound],
  ["notifications", "Notifications", Bell],
  ["users", "User access", Users],
  ["audit", "Audit history", ListChecks],
] as const;
type State = {
  me: Account;
  domains: Domain[];
  counts: Counts;
  notices: List<Notice>;
};

function Notices({ data, full }: { data: State; full: boolean }) {
  const [page, setPage] = useState(data.notices);
  const [error, setError] = useState("");
  async function mark(item: Notice) {
    try {
      await api(
        "/notifications/" + item.id,
        "PATCH",
        { read: !item.read_at },
        data.me,
      );
      location.reload();
    } catch (e) {
      setError(message(e));
    }
  }
  async function loadMore() {
    try {
      const next = await api<List<Notice>>(
        "/notifications?cursor=" + page.next_cursor,
      );
      setPage({
        items: [...page.items, ...next.items],
        next_cursor: next.next_cursor,
      });
    } catch (e) {
      setError(message(e));
    }
  }
  return (
    <section className="panel">
      <div className="row between">
        <h2>{full ? "Notifications" : "Recent notifications"}</h2>
        {!full && <Link href="/notifications">View all</Link>}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!page.items.length && (
        <div className="empty">
          <Inbox size={36} strokeWidth={1.5} />
          <h3>No notifications yet</h3>
          <p>
            Account updates for your{" "}
            {roleLabels[data.me.active_role].toLowerCase()} workspace will
            appear here.
          </p>
        </div>
      )}
      {page.items.slice(0, full ? undefined : 4).map((item) => (
        <div key={item.id} className="entry row between">
          <div>
            {item.kind === "access_granted" ? (
              "Workspace access granted"
            ) : item.kind === "review_invited" ? (
              <Link href="/invitations">New review invitation</Link>
            ) : item.kind === "review_changed" ? (
              <Link
                href={
                  data.me.active_role === "reviewer"
                    ? "/invitations"
                    : "/manuscripts"
                }
              >
                Review assignment updated
              </Link>
            ) : item.kind === "password_changed" ? (
              "Password changed"
            ) : (
              <Link href="/manuscripts">
                {item.kind.charAt(0).toUpperCase() +
                  item.kind.slice(1).replaceAll("_", " ")}
              </Link>
            )}
            <p>{new Date(item.created_at).toLocaleString()}</p>
          </div>
          <button className="text-button" onClick={() => mark(item)}>
            Mark {item.read_at ? "unread" : "read"}
          </button>
        </div>
      ))}
      {full && page.next_cursor !== null && (
        <button className="secondary" onClick={loadMore}>
          Show more
        </button>
      )}
    </section>
  );
}

export default function Workspace({
  screen,
  paperId,
}: {
  screen: string;
  paperId?: string;
}) {
  const [data, setData] = useState<State>();
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let live = true;
    Promise.all([
      api<Account>("/auth/me"),
      api<List<Domain>>("/domains"),
      api<{ counts: Counts }>("/dashboard"),
      api<List<Notice>>("/notifications"),
    ])
      .then(([me, domains, stats, notices]) => {
        if (live)
          setData({
            me,
            domains: domains.items,
            counts: stats.counts,
            notices,
          });
      })
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401)
          location.replace("/login");
        else if (live) setError(message(e));
      });
    return () => {
      live = false;
    };
  }, []);
  async function change(action: string, role?: string) {
    try {
      await api(
        "/auth/" + action,
        "POST",
        role ? { role } : undefined,
        data?.me,
      );
      location.replace(action === "logout" ? "/login" : "/dashboard");
    } catch (e) {
      setError(message(e));
    }
  }
  if (!data)
    return (
      <main className="loading" role="status">
        {error ? (
          <>
            <p>{error}</p>
            <Link href="/login">Return to sign in</Link>
          </>
        ) : (
          "Opening your workspace…"
        )}
      </main>
    );
  const { me, counts, domains } = data;
  const isAdmin = me.active_role === "admin";
  const items = navigation.filter(([key]) =>
    key === "expertise" || key === "invitations"
      ? me.active_role === "reviewer"
      : key === "reviewers"
        ? me.active_role === "editor"
        : key === "manuscripts"
          ? ["author", "editor"].includes(me.active_role)
          : isAdmin || !["users", "audit", "routing"].includes(key),
  );
  const label = items.find(([key]) => key === screen)?.[1];
  const metrics = [
    ["Research domains", counts.domains, Library],
    counts.manuscripts !== undefined
      ? (["Manuscripts", counts.manuscripts, FileText] as const)
      : (["Affiliations", counts.institutions, Building2] as const),
    isAdmin
      ? (["Active accounts", counts.active_users, Users] as const)
      : (["Active sessions", counts.sessions, Monitor] as const),
  ] as const;
  return (
    <div className="workspace">
      <aside className={open ? "sidebar open" : "sidebar"}>
        <div className="row between">
          <Link href="/dashboard">
            <Brand />
          </Link>
          <button
            aria-label="Close navigation"
            className="mobile"
            onClick={() => setOpen(false)}
          >
            <X />
          </button>
        </div>
        <label>
          Workspace
          <select
            aria-label="Workspace"
            disabled={me.roles.length === 1}
            value={me.active_role}
            onChange={(e) => change("role", e.target.value)}
          >
            {me.roles.map((r) => (
              <option key={r} value={r}>
                {roleLabels[r]}
              </option>
            ))}
          </select>
        </label>
        <nav>
          {items.map(([key, title, Icon]) => (
            <Link
              key={key}
              href={"/" + key}
              aria-current={screen === key ? "page" : undefined}
            >
              <Icon size={19} />
              {title}
              {key === "notifications" && counts.unread > 0 && (
                <b>{counts.unread}</b>
              )}
            </Link>
          ))}
        </nav>
        <button className="signout" onClick={() => change("logout")}>
          <LogOut size={18} /> Sign out
        </button>
      </aside>
      {open && (
        <button
          className="scrim"
          aria-label="Dismiss"
          onClick={() => setOpen(false)}
        />
      )}
      <div className="workspace-body">
        <header>
          <button
            className="mobile"
            aria-label="Open navigation"
            onClick={() => setOpen(true)}
          >
            <Menu />
          </button>
          <span>{roleLabels[me.active_role]}</span>
          <ChevronRight size={15} />
          {label ?? "Restricted"}
          <Link href="/profile" aria-label="Open profile" className="avatar">
            {initials(me.display_name)}
          </Link>
        </header>
        <main className="content">
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          {!label ? (
            <p role="alert">
              Switch to an authorized workspace to open this page.
            </p>
          ) : (
            <>
              {screen === "dashboard" && (
                <>
                  <div className="intro">
                    <h1>Welcome, {me.display_name.split(" ")[0]}</h1>
                    <p>
                      Your {roleLabels[me.active_role].toLowerCase()} workspace
                    </p>
                  </div>
                  <div className="metrics panel">
                    {metrics.map(([title, value, Icon]) => (
                      <div key={title}>
                        <Icon size={21} />
                        <span>{title}</span>
                        <strong>{value}</strong>
                      </div>
                    ))}
                  </div>
                  {counts.manuscripts !== undefined && (
                    <Link
                      className="panel row between submission-link"
                      href="/manuscripts"
                    >
                      {me.active_role === "author"
                        ? "Open my manuscripts"
                        : "Open assigned manuscripts"}{" "}
                      <ArrowUpRight size={18} />
                    </Link>
                  )}
                  {me.active_role === "editor" && <Analytics />}
                  <div className="overview-grid">
                    <Notices data={data} full={false} />
                    <section className="panel profile-card">
                      <div className="avatar">{initials(me.display_name)}</div>
                      <h2>{me.display_name}</h2>
                      <p>{me.email}</p>
                      <div className="tags">
                        {domains
                          .filter((d) => me.domain_ids.includes(d.id))
                          .map((d) => (
                            <span key={d.id}>{d.name}</span>
                          ))}
                      </div>
                      {me.affiliations.length ? (
                        <p>{me.affiliations[0].name}</p>
                      ) : (
                        <p>
                          Add your affiliation and research interests to
                          complete your profile.
                        </p>
                      )}
                      <Link href="/profile" className="secondary">
                        Edit profile <ArrowUpRight size={16} />
                      </Link>
                    </section>
                  </div>
                </>
              )}
              {screen === "manuscripts" &&
                (paperId ? (
                  <Submission id={paperId} me={me} domains={domains} />
                ) : (
                  <LibraryView me={me} />
                ))}
              {screen === "routing" && <Routing me={me} />}
              {screen === "expertise" && (
                <Expertise me={me} domains={domains} />
              )}
              {screen === "reviewers" && <Directory me={me} />}
              {screen === "invitations" && <Invitations me={me} />}
              {screen === "profile" && (
                <Profile
                  me={me}
                  domains={domains}
                  onSave={() => location.replace("/dashboard")}
                />
              )}
              {screen === "notifications" && <Notices data={data} full />}
              {isAdmin && ["users", "audit"].includes(screen) && (
                <Governance me={me} audit={screen === "audit"} />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
