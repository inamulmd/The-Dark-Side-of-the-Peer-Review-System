import { useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import { type Account, type Domain, api, message } from "@/lib/api";

export default function Profile({
  me,
  domains,
  onSave,
}: {
  me: Account;
  domains: Domain[];
  onSave: () => void;
}) {
  const [affiliations, setAffiliations] = useState(me.affiliations);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    const values = new FormData(event.currentTarget);
    try {
      await api(
        "/profile",
        "PATCH",
        {
          display_name: values.get("display_name"),
          bio: values.get("bio"),
          affiliations,
          domain_ids: values.getAll("domain"),
        },
        me,
        me.revision,
      );
      onSave();
    } catch (e) {
      setError(message(e));
    } finally {
      setSaving(false);
    }
  }
  return (
    <form onSubmit={save} className="panel profile-form">
      <h2>Academic profile</h2>
      <div className="form-grid">
        <label>
          Full name
          <input
            name="display_name"
            required
            maxLength={100}
            defaultValue={me.display_name}
          />
        </label>
        <label>
          Email address
          <input readOnly value={me.email} />
        </label>
      </div>
      <label>
        Biography
        <textarea
          placeholder="Describe your work and academic interests"
          name="bio"
          rows={4}
          maxLength={1200}
          defaultValue={me.bio}
        />
      </label>
      <fieldset>
        <legend>Institutional affiliations</legend>
        {affiliations.map((item, index) => {
          const update = (change: Partial<typeof item>) =>
            setAffiliations(
              affiliations.map((a, i) =>
                i === index ? { ...a, ...change } : a,
              ),
            );
          return (
            <div className="affiliation" key={index}>
              <label>
                Institution
                <input
                  required
                  maxLength={160}
                  value={item.name}
                  onChange={(e) => update({ name: e.target.value })}
                />
              </label>
              <label>
                Start date
                <input
                  type="date"
                  required
                  value={item.starts}
                  onChange={(e) => update({ starts: e.target.value })}
                />
              </label>
              <label>
                End date (optional)
                <input
                  type="date"
                  min={item.starts}
                  value={item.ends ?? ""}
                  onChange={(e) => update({ ends: e.target.value || null })}
                />
              </label>
              <button
                className="icon"
                type="button"
                aria-label="Remove affiliation"
                onClick={() =>
                  setAffiliations(affiliations.filter((_, i) => i !== index))
                }
              >
                <Trash2 size={17} />
              </button>
            </div>
          );
        })}
        <button
          className="secondary"
          type="button"
          disabled={affiliations.length >= 12}
          onClick={() =>
            setAffiliations([
              ...affiliations,
              { name: "", starts: "", ends: null },
            ])
          }
        >
          <Plus size={16} /> Add affiliation
        </button>
      </fieldset>
      <fieldset>
        <legend>Research domains</legend>
        <div className="check-grid">
          {domains.map((d) => (
            <label className="choice" key={d.id}>
              <input
                type="checkbox"
                name="domain"
                value={d.id}
                defaultChecked={me.domain_ids.includes(d.id)}
              />
              {d.name}
            </label>
          ))}
        </div>
      </fieldset>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <button className="primary compact" disabled={saving}>
        {saving ? "Saving…" : "Save profile"}
      </button>
    </form>
  );
}
