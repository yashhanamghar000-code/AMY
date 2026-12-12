import { ListField, TextArea, TextField } from "../../components/ui/Form";
import type { CompanyProfile } from "../../types/account";

export const EMPTY_PROFILE: CompanyProfile = {
  company_name: "",
  website: "",
  industry: "",
  description: "",
  brand_voice: "",
  preferred_cta: "",
  visual_style: "",
  language: "",
  region: "",
  target_audience: [],
  services: [],
  content_pillars: [],
  preferred_hashtags: [],
  topics_to_avoid: [],
  competitors: [],
  brand_colors: [],
  logo_asset_id: "",
  voice_examples: [],
};

export type ProfileSection = "company" | "audience" | "content";

type Change = <K extends keyof CompanyProfile>(key: K, value: CompanyProfile[K]) => void;

/** The company-profile fields, grouped in the three onboarding steps. */
export function ProfileFields({
  section,
  profile,
  onChange,
  disabled,
}: {
  section: ProfileSection;
  profile: CompanyProfile;
  onChange: Change;
  disabled?: boolean;
}) {
  if (section === "company") {
    return (
      <>
        <TextField label="Company name *" value={profile.company_name} onChange={(v) => onChange("company_name", v)} disabled={disabled} />
        <TextField label="Website" value={profile.website} onChange={(v) => onChange("website", v)} placeholder="https://" disabled={disabled} />
        <TextField label="Industry *" value={profile.industry} onChange={(v) => onChange("industry", v)} placeholder="e.g. Logistics software" disabled={disabled} />
        <TextArea
          label="What does the company do? *"
          value={profile.description}
          onChange={(v) => onChange("description", v)}
          hint="Two or three sentences. The agents use this in every post."
          disabled={disabled}
        />
        <ListField label="Products / services" value={profile.services} onChange={(v) => onChange("services", v)} disabled={disabled} />
      </>
    );
  }
  if (section === "audience") {
    return (
      <>
        <ListField
          label="Target audience *"
          value={profile.target_audience}
          onChange={(v) => onChange("target_audience", v)}
          hint="Who should the posts speak to? e.g. CFOs, HR managers"
          disabled={disabled}
        />
        <TextField
          label="Brand voice *"
          value={profile.brand_voice}
          onChange={(v) => onChange("brand_voice", v)}
          placeholder="e.g. Friendly, expert, no jargon"
          disabled={disabled}
        />
        <TextField label="Preferred call to action" value={profile.preferred_cta} onChange={(v) => onChange("preferred_cta", v)} placeholder="e.g. Book a demo" disabled={disabled} />
        <div className="form-row">
          <TextField label="Language" value={profile.language} onChange={(v) => onChange("language", v)} placeholder="English" disabled={disabled} />
          <TextField label="Region" value={profile.region} onChange={(v) => onChange("region", v)} placeholder="e.g. India, EU" disabled={disabled} />
        </div>
      </>
    );
  }
  return (
    <>
      <ListField label="Content pillars" value={profile.content_pillars} onChange={(v) => onChange("content_pillars", v)} hint="Themes you want to be known for." disabled={disabled} />
      <ListField label="Preferred hashtags" value={profile.preferred_hashtags} onChange={(v) => onChange("preferred_hashtags", v)} disabled={disabled} />
      <ListField label="Competitors" value={profile.competitors} onChange={(v) => onChange("competitors", v)} hint="Used by the competitor agent." disabled={disabled} />
      <ListField label="Topics to avoid" value={profile.topics_to_avoid} onChange={(v) => onChange("topics_to_avoid", v)} disabled={disabled} />
      <TextField label="Visual style for images" value={profile.visual_style} onChange={(v) => onChange("visual_style", v)} placeholder="e.g. clean, blue and white, no people" disabled={disabled} />
    </>
  );
}

export function normalizeProfile(profile: Partial<CompanyProfile>): CompanyProfile {
  const merged = { ...EMPTY_PROFILE, ...profile };
  return Object.fromEntries(
    Object.entries(merged).map(([key, value]) => [key, value ?? (Array.isArray(EMPTY_PROFILE[key as keyof CompanyProfile]) ? [] : "")])
  ) as unknown as CompanyProfile;
}

export function cleanProfile(profile: CompanyProfile): CompanyProfile {
  const cleaned = { ...profile };
  for (const key of Object.keys(cleaned) as (keyof CompanyProfile)[]) {
    const value = cleaned[key];
    if (Array.isArray(value)) {
      (cleaned[key] as string[]) = value.map((item) => item.trim()).filter(Boolean);
    } else {
      (cleaned[key] as string) = String(value).trim();
    }
  }
  return cleaned;
}
