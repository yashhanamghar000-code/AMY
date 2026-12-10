import { useEffect, useState } from "react";

import { useRouter } from "../../app/router";
import { errorMessage, Loading, Notice } from "../../components/ui/Form";
import { useAuth } from "../../contexts/AuthContext";
import { completeOnboarding, getProfile, updateProfile } from "../../services/api/workspaces";
import type { CompanyProfile } from "../../types/account";
import { cleanProfile, normalizeProfile, ProfileFields, type ProfileSection } from "./profileForm";

const STEPS: { id: ProfileSection; title: string; intro: string }[] = [
  { id: "company", title: "Your company", intro: "Tell AMY what your company does." },
  { id: "audience", title: "Audience & voice", intro: "Who you talk to and how you sound." },
  { id: "content", title: "Content", intro: "Optional: themes, hashtags and competitors. You can change these later." },
];

const FIELD_LABELS: Record<string, string> = {
  company_name: "company name",
  industry: "industry",
  description: "description",
  target_audience: "target audience",
  brand_voice: "brand voice",
};

export function OnboardingPage() {
  const { workspace, can, refresh } = useAuth();
  const { navigate } = useRouter();
  const [profile, setProfile] = useState<CompanyProfile | null>(null);
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getProfile()
      .then((data) =>
        setProfile(normalizeProfile({ ...data.profile, company_name: data.profile.company_name || workspace?.name || "" }))
      )
      .catch((err) => setError(errorMessage(err)));
  }, [workspace?.id, workspace?.name]);

  if (!can("manage_profile")) {
    return (
      <div className="page narrow">
        <Notice>An admin of {workspace?.name} still needs to finish setting up the company profile.</Notice>
      </div>
    );
  }
  if (!profile) {
    return error ? <Notice kind="error">{error}</Notice> : <Loading />;
  }

  const change = <K extends keyof CompanyProfile>(key: K, value: CompanyProfile[K]) =>
    setProfile((current) => (current ? { ...current, [key]: value } : current));

  const save = async (finish: boolean) => {
    setBusy(true);
    setError("");
    try {
      const saved = await updateProfile(cleanProfile(profile));
      if (!finish) {
        setStep((s) => s + 1);
        return;
      }
      if (saved.missing.length) {
        setError(`Please fill in: ${saved.missing.map((f) => FIELD_LABELS[f] ?? f).join(", ")}.`);
        setStep(saved.missing.some((f) => ["company_name", "industry", "description"].includes(f)) ? 0 : 1);
        return;
      }
      await completeOnboarding();
      await refresh();
      navigate("/", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const current = STEPS[step];
  const last = step === STEPS.length - 1;

  return (
    <div className="page narrow">
      <div className="page-header">
        <div>
          <div className="eyebrow">
            SET UP · STEP {step + 1} OF {STEPS.length}
          </div>
          <h1>{current.title}</h1>
          <p className="muted">{current.intro}</p>
        </div>
      </div>
      <div className="stepper">
        {STEPS.map((s, i) => (
          <span key={s.id} className={i === step ? "active" : i < step ? "done" : ""}>
            {s.title}
          </span>
        ))}
      </div>
      <div className="panel card form">
        {error && <Notice kind="error">{error}</Notice>}
        <ProfileFields section={current.id} profile={profile} onChange={change} disabled={busy} />
        <div className="form-actions">
          {step > 0 && (
            <button className="btn" type="button" onClick={() => setStep(step - 1)} disabled={busy}>
              Back
            </button>
          )}
          <button className="btn btn-primary" type="button" onClick={() => void save(last)} disabled={busy}>
            {busy ? "Saving…" : last ? "Finish setup" : "Continue"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default OnboardingPage;
