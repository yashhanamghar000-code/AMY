import { useState } from "react";

import { cleanList, errorMessage, ListField, Notice, TextArea, TextField } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { useBrand } from "../../contexts/BrandContext";
import { createBrand, deleteBrand, updateBrand } from "../../services/api/team";
import type { Brand, BrandProfile } from "../../types/team";

const EMPTY: Required<Pick<BrandProfile, "company_name" | "description" | "brand_voice" | "preferred_cta">> & {
  target_audience: string[];
  content_pillars: string[];
  preferred_hashtags: string[];
  brand_colors: string[];
} = {
  company_name: "",
  description: "",
  brand_voice: "",
  preferred_cta: "",
  target_audience: [],
  content_pillars: [],
  preferred_hashtags: [],
  brand_colors: [],
};

type Draft = typeof EMPTY & { name: string };

function toDraft(brand?: Brand): Draft {
  return { ...EMPTY, ...(brand?.profile ?? {}), name: brand?.name ?? "" } as Draft;
}

/** Only filled-in fields override the company profile. */
export function draftProfile(draft: Draft): BrandProfile {
  const profile: BrandProfile = {};
  for (const key of ["company_name", "description", "brand_voice", "preferred_cta"] as const) {
    if (draft[key].trim()) profile[key] = draft[key].trim();
  }
  for (const key of ["target_audience", "content_pillars", "preferred_hashtags", "brand_colors"] as const) {
    const items = cleanList(draft[key]);
    if (items.length) profile[key] = items;
  }
  return profile;
}

function BrandForm({ initial, onSave, onCancel, busy }: { initial: Draft; onSave: (d: Draft) => void; onCancel: () => void; busy: boolean }) {
  const [draft, setDraft] = useState(initial);
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft((d) => ({ ...d, [key]: value }));
  return (
    <div className="form brand-form">
      <TextField label="Brand name" value={draft.name} onChange={(v) => set("name", v)} maxLength={80} disabled={busy} />
      <p className="muted small">Leave a field empty to use the company profile.</p>
      <div className="form-row">
        <TextField label="Name in posts" value={draft.company_name} onChange={(v) => set("company_name", v)} disabled={busy} />
        <TextField label="Call to action" value={draft.preferred_cta} onChange={(v) => set("preferred_cta", v)} disabled={busy} />
      </div>
      <TextArea label="What this brand offers" value={draft.description} onChange={(v) => set("description", v)} rows={2} disabled={busy} />
      <TextField label="Brand voice" value={draft.brand_voice} onChange={(v) => set("brand_voice", v)} disabled={busy} />
      <div className="form-row">
        <ListField label="Audience" value={draft.target_audience} onChange={(v) => set("target_audience", v)} disabled={busy} />
        <ListField label="Content pillars" value={draft.content_pillars} onChange={(v) => set("content_pillars", v)} disabled={busy} />
      </div>
      <div className="form-row">
        <ListField label="Hashtags" value={draft.preferred_hashtags} onChange={(v) => set("preferred_hashtags", v)} disabled={busy} />
        <ListField
          label="Brand colours"
          hint="Hex colours, e.g. #0f3d5e, #f59e0b"
          value={draft.brand_colors}
          onChange={(v) => set("brand_colors", v)}
          disabled={busy}
        />
      </div>
      <div className="form-actions">
        <button className="btn" type="button" onClick={onCancel} disabled={busy}>
          Cancel
        </button>
        <button className="btn btn-primary" type="button" onClick={() => onSave(draft)} disabled={busy || !draft.name.trim()}>
          Save brand
        </button>
      </div>
    </div>
  );
}

export function BrandsSettings() {
  const { can } = useAuth();
  const { brands, brand: selected, reload, selectBrand } = useBrand();
  const [editing, setEditing] = useState<string | null>(null); // brand id or "new"
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const canEdit = can("manage_profile");

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try {
      await work();
      setEditing(null);
      await reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const save = (id: string | null) => (draft: Draft) =>
    void act(() =>
      id
        ? updateBrand(id, { name: draft.name.trim(), profile: draftProfile(draft) })
        : createBrand({ name: draft.name.trim(), profile: draftProfile(draft) })
    );

  return (
    <div className="panel card">
      <p className="muted">
        For agencies: several brands in one company. Pick a brand at the top of the page and AMY writes and designs with its
        voice, audience, hashtags and colours. Posts remember their brand.
      </p>
      {!canEdit && <Notice>Only admins can add or change brands.</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      {brands.length === 0 && editing !== "new" && <p className="muted small">No brands yet: AMY uses the company profile.</p>}
      <ul className="schedule-list">
        {brands.map((b) => (
          <li key={b.id}>
            {editing === b.id ? (
              <BrandForm initial={toDraft(b)} onSave={save(b.id)} onCancel={() => setEditing(null)} busy={busy} />
            ) : (
              <>
                <div>
                  <strong>
                    {b.name}
                    {selected?.id === b.id ? " · selected" : ""}
                  </strong>
                  <span className="muted small">
                    {Object.keys(b.profile).length
                      ? `Overrides: ${Object.keys(b.profile).join(", ").replace(/_/g, " ")}`
                      : "Uses the company profile"}
                  </span>
                </div>
                <div className="row-actions">
                  <button className="btn btn-small" type="button" onClick={() => selectBrand(selected?.id === b.id ? null : b.id)}>
                    {selected?.id === b.id ? "Use company" : "Work on this brand"}
                  </button>
                  {canEdit && (
                    <>
                      <button className="btn btn-small" type="button" onClick={() => setEditing(b.id)} disabled={busy}>
                        Edit
                      </button>
                      <button
                        className="btn btn-small btn-ghost-danger"
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          window.confirm(`Delete the brand ${b.name}? Its posts stay.`) &&
                          void act(async () => {
                            await deleteBrand(b.id);
                            if (selected?.id === b.id) selectBrand(null);
                          })
                        }
                      >
                        Delete
                      </button>
                    </>
                  )}
                </div>
              </>
            )}
          </li>
        ))}
      </ul>
      {canEdit &&
        (editing === "new" ? (
          <BrandForm initial={toDraft()} onSave={save(null)} onCancel={() => setEditing(null)} busy={busy} />
        ) : (
          <button className="btn btn-primary" type="button" onClick={() => setEditing("new")} disabled={busy}>
            Add brand
          </button>
        ))}
    </div>
  );
}
