import { useState } from "react";
import { ArrowUp, Plus, Trash2 } from "lucide-react";
import type { Domain } from "@/lib/api";
import type { Metadata, Author } from "./types";

type Props = {
  data: Metadata;
  domains: Domain[];
  disabled: boolean;
  dirty: boolean;
  onChange: () => void;
  onSave: (value: Metadata) => void;
};
export function DraftForm({
  data,
  domains,
  disabled,
  dirty,
  onChange,
  onSave,
}: Props) {
  const [people, setPeople] = useState<Author[]>(data.authors);
  function changePeople(next: Author[]) {
    setPeople(next);
    onChange();
  }
  return (
    <form
      className="panel"
      onChange={onChange}
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        onSave({
          title: String(form.get("title")).trim(),
          abstract: String(form.get("abstract")).trim(),
          keywords: String(form.get("keywords"))
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          domain_ids: form.getAll("domain").map(String),
          authors: people,
        });
      }}
    >
      <fieldset className="paper-stack" disabled={disabled}>
        <h2>Manuscript details</h2>
        <label>
          Title
          <input
            name="title"
            maxLength={500}
            defaultValue={data.title}
            placeholder="Enter the full manuscript title"
          />
        </label>
        <label>
          Abstract
          <textarea
            rows={6}
            maxLength={10000}
            name="abstract"
            defaultValue={data.abstract}
          />
        </label>
        <label>
          Keywords
          <input
            name="keywords"
            placeholder="Separate keywords with commas"
            defaultValue={data.keywords.join(", ")}
          />
        </label>
        <div>
          <h3>Authors</h3>
          <p>Use publication order and include your account email.</p>
        </div>
        {people.map((person, index) => (
          <div className="contributor paper-stack" key={index}>
            <div className="row between">
              <strong>Author {index + 1}</strong>
              <div className="row">
                {index > 0 && (
                  <button
                    type="button"
                    className="text-button row"
                    onClick={() => {
                      const next = [...people];
                      next.splice(index, 1);
                      next.splice(index - 1, 0, person);
                      changePeople(next);
                    }}
                  >
                    <ArrowUp size={15} />
                    Move up
                  </button>
                )}
                {people.length > 1 && (
                  <button
                    type="button"
                    aria-label={"Remove author " + (index + 1)}
                    onClick={() =>
                      changePeople(people.filter((_, i) => i !== index))
                    }
                  >
                    <Trash2 size={16} />
                  </button>
                )}
              </div>
            </div>
            <div className="form-grid">
              {(["name", "email", "affiliation"] as const).map((field) => (
                <label key={field}>
                  {field === "name"
                    ? "Full name"
                    : field === "email"
                      ? "Email"
                      : "Affiliation"}
                  <input
                    type={field === "email" ? "email" : "text"}
                    maxLength={
                      field === "affiliation"
                        ? 300
                        : field === "name"
                          ? 160
                          : 254
                    }
                    value={person[field]}
                    onChange={(e) =>
                      setPeople(
                        people.map((a, i) =>
                          index === i ? { ...a, [field]: e.target.value } : a,
                        ),
                      )
                    }
                  />
                </label>
              ))}
            </div>
          </div>
        ))}
        <button
          className="text-button row"
          type="button"
          disabled={people.length >= 100}
          onClick={() =>
            changePeople([...people, { name: "", email: "", affiliation: "" }])
          }
        >
          <Plus size={16} />
          Add author
        </button>
        <h3>Research domains</h3>
        <div className="check-grid">
          {domains.map((d) => (
            <label className="choice" key={d.id}>
              <input
                name="domain"
                type="checkbox"
                defaultChecked={data.domain_ids.includes(d.id)}
                value={d.id}
              />
              {d.name}
            </label>
          ))}
        </div>
        <div className="row between">
          <p aria-live="polite">{dirty ? "Unsaved changes" : "Draft saved"}</p>
          <button className="primary compact" disabled={!dirty}>
            Save draft
          </button>
        </div>
      </fieldset>
    </form>
  );
}

export function MetadataView({
  data,
  domains,
}: {
  data: Metadata;
  domains: Domain[];
}) {
  return (
    <section className="panel paper-stack">
      <h2>Version details</h2>
      <div>
        <h3>Authors</h3>
        {data.authors.map((a, i) => (
          <p key={i}>
            {i + 1}. {a.name} · {a.affiliation} · {a.email}
          </p>
        ))}
      </div>
      <div>
        <h3>Abstract</h3>
        <p className="source-text">{data.abstract || "No abstract saved."}</p>
      </div>
      <div>
        <h3>Keywords</h3>
        <p>{data.keywords.join(", ")}</p>
      </div>
      <div>
        <h3>Research domains</h3>
        <div className="tags">
          {domains
            .filter((d) => data.domain_ids.includes(d.id))
            .map((d) => (
              <span key={d.id}>{d.name}</span>
            ))}
        </div>
      </div>
    </section>
  );
}
