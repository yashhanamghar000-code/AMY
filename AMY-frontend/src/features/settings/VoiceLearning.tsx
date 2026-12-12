import { useState } from "react";

import { errorMessage, Notice, TextArea } from "../../components/ui/Form";
import { learnVoice } from "../../services/api/workspaces";
import type { VoiceProposal } from "../../types/account";

/** Split pasted posts on lines that contain only "---". */
export function splitSamples(text: string): string[] {
  return text
    .split(/^\s*-{3,}\s*$/m)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

const STAT_LABELS: Record<string, string> = {
  avg_words_per_post: "words per post",
  avg_words_per_sentence: "words per sentence",
  questions_per_post: "questions per post",
  emojis_per_post: "emojis per post",
  hashtags_per_post: "hashtags per post",
};

/** Learn the brand voice from 3-10 earlier posts; the user applies the proposal, then saves. */
export function VoiceLearning({
  disabled,
  onApply,
}: {
  disabled: boolean;
  onApply: (brandVoice: string, examples: string[]) => void;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [proposal, setProposal] = useState<VoiceProposal | null>(null);
  const samples = splitSamples(text);

  const learn = async () => {
    setBusy(true);
    setError("");
    try {
      setProposal(await learnVoice(samples.slice(0, 10)));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="voice-learning">
      <TextArea
        label="Paste 3–10 of your earlier LinkedIn posts"
        rows={6}
        value={text}
        onChange={setText}
        hint={`Put a line with --- between posts. ${samples.length} post${samples.length === 1 ? "" : "s"} found.`}
        disabled={disabled || busy}
      />
      {error && <Notice kind="error">{error}</Notice>}
      <div className="form-actions wrap">
        <button className="btn" type="button" onClick={() => void learn()} disabled={disabled || busy || samples.length < 3}>
          {busy ? "Learning…" : "Learn our voice"}
        </button>
      </div>
      {proposal && (
        <div className="suggestion">
          <strong>{proposal.summary}</strong>
          {proposal.do.length > 0 && (
            <ul className="small">
              {proposal.do.map((d) => (
                <li key={d}>Do: {d}</li>
              ))}
              {proposal.dont.map((d) => (
                <li key={d}>Don't: {d}</li>
              ))}
            </ul>
          )}
          {proposal.example_phrases.length > 0 && (
            <p className="small">Phrases: {proposal.example_phrases.map((p) => `“${p}”`).join(" · ")}</p>
          )}
          <p className="muted small">
            Measured:{" "}
            {Object.entries(STAT_LABELS)
              .filter(([key]) => typeof proposal.stats[key] === "number")
              .map(([key, label]) => `${proposal.stats[key]} ${label}`)
              .join(", ")}
          </p>
          <div className="form-actions wrap">
            <button
              className="btn btn-primary btn-small"
              type="button"
              onClick={() => {
                onApply(proposal.brand_voice, proposal.example_phrases);
                setProposal(null);
              }}
              disabled={disabled}
            >
              Use as our brand voice
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
