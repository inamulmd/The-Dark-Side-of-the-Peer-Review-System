export type Role = "author" | "reviewer" | "editor" | "admin";
export const roleLabels: Record<Role, string> = {
  author: "Author",
  reviewer: "Reviewer",
  editor: "Editor",
  admin: "Administrator",
};
export type Affiliation = { name: string; starts: string; ends: string | null };
export type Account = {
  id: string;
  display_name: string;
  email: string;
  verified: boolean;
  roles: Role[];
  active_role: Role;
  affiliations: Affiliation[];
  bio: string;
  domain_ids: string[];
  revision: number;
  csrf: string;
};
export type List<T> = { items: T[]; next_cursor: number | null };
export type Domain = { id: string; name: string };
export type Notice = {
  id: string;
  kind: string;
  created_at: string;
  read_at: string | null;
};
export type DirectoryEntry = Pick<
  Account,
  "id" | "display_name" | "email" | "revision" | "roles"
> & { status: "active" | "disabled" | "pending" };
export type AuditEvent = {
  id: string;
  created_at: string;
  action: string;
  actor: string | null;
  subject: string | null;
  detail: string | null;
};
export type Counts = {
  domains: number;
  institutions: number;
  unread: number;
  sessions: number;
  active_users?: number;
  manuscripts?: number;
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  user?: Account,
  revision?: number,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  if (user) headers["X-CSRF-Token"] = user.csrf;
  if (revision !== undefined) headers["If-Match"] = `"${revision}"`;
  const request = () =>
    fetch("/api/v1" + path, {
      method,
      body: body instanceof FormData ? body : JSON.stringify(body),
      headers,
      cache: "no-store",
      credentials: "same-origin",
    });
  // A local proxy can lose a keep-alive connection during slow processing.
  // Replay a read once, never a mutation or a permission denial.
  let res: Response;
  try {
    res = await request();
  } catch (error) {
    if (method !== "GET" || !(error instanceof TypeError)) throw error;
    res = await request();
    return readResponse<T>(res);
  }
  if (
    method === "GET" &&
    (res.status === 502 ||
      res.status === 504 ||
      (res.status === 500 &&
        !res.headers.get("content-type")?.includes("application/json")))
  ) {
    res = await request();
  }
  return readResponse<T>(res);
}
async function readResponse<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok || !data)
    throw new ApiError(
      res.status,
      data?.message ??
        "The service is unavailable. Check the API and try again.",
    );
  return data as T;
}
export function initials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => Array.from(word)[0])
    .join("")
    .toUpperCase();
}
export function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}
