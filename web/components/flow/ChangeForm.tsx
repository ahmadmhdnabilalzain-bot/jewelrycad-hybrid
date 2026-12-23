import { useState } from "react";
import { useAction, type StepProps } from "./useAction";

/** "Ask for changes": from the review, and from the payment page as long as nothing is paid. */
export function ChangeForm({ job, onJob, onCancel }: StepProps & { onCancel: () => void }) {
  const [text, setText] = useState("");
  const { busy, error, run } = useAction(onJob);
  return (
    <div className="section">
      <label className="label" htmlFor="changes">What should we change?</label>
      <textarea id="changes" value={text} onChange={(e) => setText(e.target.value)} placeholder="For example: make it in white gold, or use smaller stones on the sides." maxLength={1000} />
      <p className="hint">We&apos;ll tell you for each change whether we could make it. If none is possible, your design stays as it is.</p>
      {error && <div className="error" role="alert">{error}</div>}
      <div className="actions">
        <button className="btn btn-primary" disabled={busy || text.trim().length < 3} onClick={() => run(`/api/jobs/${job.id}/review`, { action: "changes", text })}>
          Send changes
        </button>
        <button className="btn btn-ghost" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
