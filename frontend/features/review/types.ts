export type Passage = {
  chunk_id: string;
  version_id: string;
  quote: string;
  page: number;
  section: string;
  start_at: number;
  end_at: number;
  cosine?: number;
  lexical?: number;
  dense?: number;
  clipped?: boolean;
};
export type Note = {
  body: string;
  category: string;
  audience: string;
  chunk_id?: string | null;
};
export type Suggestion = {
  id: string;
  title: string;
  description: string;
  severity: string;
  improvement: string;
  category: string;
  disposition: string;
  edited_text: string | null;
  feedback: string;
  evidence: Passage[];
};
export type Draft = {
  summary: string;
  private_note: string;
  recommendation: string | null;
  comments: Note[];
  scores: Record<string, number>;
};
export type Job = {
  workflow?: "single" | "team";
  steps?: {
    role: string;
    tokens?: number;
    ms?: number;
    count?: number;
    verdict?: string;
  }[];
  tokens?: number;
  id: string;
  status: string;
  category: string;
  error_code?: string;
};
export type Review = Draft & {
  id: string;
  assignment_id: string;
  version_id: string;
  paper: string;
  revision: number;
  incorporated: string[];
  submitted_at: string | null;
  invalidated_at: string | null;
  rubric: Record<string, string>;
  sections: string[];
  available: boolean;
  suggestions: Suggestion[];
  job: Job | null;
  sources?: Record<string, Passage>;
};
export const names: Record<string, string> = {
  originality: "Originality",
  methodology: "Methodology",
  technical_quality: "Technical quality",
  writing_clarity: "Writing clarity",
  significance: "Significance",
  experimental_evaluation: "Experimental evaluation",
  reproducibility: "Reproducibility",
};
export const label = (key: string) =>
  key.charAt(0).toUpperCase() + key.slice(1).replaceAll("_", " ");
