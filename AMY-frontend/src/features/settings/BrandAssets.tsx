import { useRef, useState } from "react";

import { errorMessage, Notice } from "../../components/ui/Form";
import { assetUrl } from "../../services/api/creative";
import { removeLogo, uploadLogo } from "../../services/api/workspaces";
import type { ProfileResponse } from "../../types/account";

const MAX_COLORS = 4;
const HEX = /^#[0-9a-f]{6}$/i;

export function normalizeColors(colors: string[]): string[] {
  return colors
    .map((c) => c.trim().toLowerCase())
    .map((c) => (/^#[0-9a-f]{3}$/.test(c) ? `#${c[1]}${c[1]}${c[2]}${c[2]}${c[3]}${c[3]}` : c))
    .filter((c) => HEX.test(c))
    .slice(0, MAX_COLORS);
}

/** Brand colours (saved with the profile) and the logo (uploaded straight away). */
export function BrandAssets({
  colors,
  onColors,
  logoAssetId,
  onLogo,
  disabled,
}: {
  colors: string[];
  onColors: (colors: string[]) => void;
  logoAssetId: string;
  onLogo: (result: ProfileResponse) => void;
  disabled: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const list = normalizeColors(colors);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setError("");
    if (file.size > 2_000_000) {
      setError("The logo must be smaller than 2 MB.");
      return;
    }
    setBusy(true);
    try {
      onLogo(await uploadLogo(file));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  const remove = async () => {
    setBusy(true);
    try {
      onLogo(await removeLogo());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="form">
      {error && <Notice kind="error">{error}</Notice>}
      <div className="field">
        <span className="field-label">Brand colours</span>
        <div className="brand-colors">
          {list.map((color, index) => (
            <span key={index} className="brand-colors">
              <input
                type="color"
                aria-label={`Brand colour ${index + 1}`}
                value={color}
                disabled={disabled}
                onChange={(e) => onColors(list.map((c, i) => (i === index ? e.target.value : c)))}
              />
              {!disabled && (
                <button className="btn btn-small" type="button" onClick={() => onColors(list.filter((_, i) => i !== index))}>
                  Remove
                </button>
              )}
            </span>
          ))}
          {!disabled && list.length < MAX_COLORS && (
            <button className="btn btn-small" type="button" onClick={() => onColors([...list, "#0a66c2"])}>
              Add colour
            </button>
          )}
        </div>
        <span className="field-hint">The first colour is used for poster panels, the second for buttons.</span>
      </div>
      <div className="field">
        <span className="field-label">Logo</span>
        {logoAssetId ? (
          <img className="logo-preview" src={assetUrl(logoAssetId)} alt="Company logo" />
        ) : (
          <span className="muted small">No logo yet: posters show the company name instead.</span>
        )}
        {!disabled && (
          <div className="downloads">
            <input
              ref={input}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              hidden
              onChange={(e) => void upload(e.target.files?.[0])}
            />
            <button className="btn btn-small" type="button" onClick={() => input.current?.click()} disabled={busy}>
              {busy ? "Uploading…" : logoAssetId ? "Replace logo" : "Upload logo"}
            </button>
            {logoAssetId && (
              <button className="btn btn-small btn-ghost-danger" type="button" onClick={() => void remove()} disabled={busy}>
                Remove logo
              </button>
            )}
          </div>
        )}
        <span className="field-hint">PNG, JPEG or WebP, up to 2 MB. A transparent PNG looks best.</span>
      </div>
    </div>
  );
}
