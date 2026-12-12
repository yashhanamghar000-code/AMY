import { useEffect, useState } from "react";

import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { getProfile, updateProfile } from "../../services/api/workspaces";
import type { CompanyProfile } from "../../types/account";
import { BrandAssets } from "./BrandAssets";
import { VoiceLearning } from "./VoiceLearning";
import { cleanProfile, normalizeProfile, ProfileFields } from "../onboarding/profileForm";

export function CompanySettings() {
  const { can, workspace, refresh } = useAuth();
  const [profile, setProfile] = useState<CompanyProfile | null>(null);
  const [missing, setMissing] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [voiceNote, setVoiceNote] = useState("");
  const readOnly = !can("manage_profile");

  useEffect(() => {
    getProfile()
      .then((data) => {
        setProfile(normalizeProfile(data.profile));
        setMissing(data.missing);
      })
      .catch((err) => setError(errorMessage(err)));
  }, [workspace?.id]);

  if (!profile) {
    return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  }

  const change = <K extends keyof CompanyProfile>(key: K, value: CompanyProfile[K]) => {
    setSaved(false);
    setProfile((current) => (current ? { ...current, [key]: value } : current));
  };

  const save = async () => {
    setBusy(true);
    setError("");
    try {
      const result = await updateProfile(cleanProfile(profile));
      setProfile(normalizeProfile(result.profile));
      setMissing(result.missing);
      setSaved(true);
      await refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel card form">
      <p className="muted">Every agent uses this profile to write in your company's voice. Nothing is shared between companies.</p>
      {readOnly && <Notice>Only admins can change the company profile.</Notice>}
      {missing.length > 0 && <Notice>Still missing: {missing.join(", ").replace(/_/g, " ")}.</Notice>}
      {error && <Notice kind="error">{error}</Notice>}
      {saved && <Notice kind="success">Profile saved.</Notice>}
      <h2>Company</h2>
      <ProfileFields section="company" profile={profile} onChange={change} disabled={readOnly || busy} />
      <h2>Audience & voice</h2>
      <ProfileFields section="audience" profile={profile} onChange={change} disabled={readOnly || busy} />
      {!readOnly && (
        <>
          <h3>Learn our voice from earlier posts</h3>
          {voiceNote && <Notice kind="success">{voiceNote}</Notice>}
          <VoiceLearning
            disabled={busy}
            onApply={(brandVoice, examples) => {
              change("brand_voice", brandVoice);
              change("voice_examples", examples);
              setVoiceNote("The Brand voice field above now holds the learned voice. Click “Save profile” to keep it.");
            }}
          />
        </>
      )}
      <h2>Content</h2>
      <ProfileFields section="content" profile={profile} onChange={change} disabled={readOnly || busy} />
      <h2>Brand for posters</h2>
      <BrandAssets
        colors={profile.brand_colors}
        onColors={(colors) => change("brand_colors", colors)}
        logoAssetId={profile.logo_asset_id}
        onLogo={(result) => setProfile((current) => (current ? { ...current, logo_asset_id: result.profile.logo_asset_id ?? "" } : current))}
        disabled={readOnly || busy}
      />
      {!readOnly && (
        <div className="form-actions">
          <button className="btn btn-primary" type="button" onClick={() => void save()} disabled={busy}>
            {busy ? "Saving…" : "Save profile"}
          </button>
        </div>
      )}
    </div>
  );
}
