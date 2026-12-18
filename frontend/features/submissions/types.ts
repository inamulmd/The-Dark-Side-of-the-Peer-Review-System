export type Author = { name: string; email: string; affiliation: string };
export type Metadata = {
  title: string;
  abstract: string;
  keywords: string[];
  authors: Author[];
  domain_ids: string[];
};
export type Job = {
  id: string;
  kind: "validate" | "extract";
  status: string;
  error_code: string | null;
  attempts: number;
};
export type Paper = {
  blind_ready: boolean;
  id: string;
  version_id: string;
  number: number;
  state: string;
  mode: string | null;
  document_id: string | null;
  updated_at: string;
  submitted_at: string | null;
  sha256: string | null;
  pages: number | null;
  upload_number: number | null;
  revision: number;
  metadata: Metadata;
  job: Job | null;
};
export type History = {
  id: number;
  kind: string;
  role: string;
  created_at: string;
};
export type Package = {
  outcome: string;
  rationale: string;
  version: number;
  feedback: { label: string; body: string }[];
};
export type Version = {
  replies: string[] | null;
  released: Package | null;
  request: string | null;
  letter: string | null;
  extracted: boolean;
  id: string;
  number: number;
  uploads:
    | {
        id: string;
        number: number;
        pages: number;
        sha256: string;
        created_at: string;
      }[]
    | null;
};
export type Evidence = {
  id: string;
  method: string;
  sha256: string;
  effective_metadata: Record<string, string>;
  corrections: {
    id: string;
    role: string;
    field: string;
    replacement: string;
    reason: string;
    created_at: string;
  }[];
  evidence: {
    flags: string[];
    metadata: Record<string, string>;
    pages: {
      page: number;
      columns: number;
      characters: number;
      captions: { text: string }[];
      tables: { cells: (string | null)[][] }[];
    }[];
    sections: {
      name: string;
      page: number;
      heading: string;
      text: string;
      boxes: number[][];
    }[];
  };
};
export const stamp = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
export const documentUrl = (v: string) => "/api/v1/versions/" + v + "/document";
