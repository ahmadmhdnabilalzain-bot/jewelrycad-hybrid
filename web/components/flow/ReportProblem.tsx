import { useState, type FormEvent } from "react";
import { KARAT_INFO, REPORT_CATEGORIES, REPORT_PARTS } from "@/lib/copy";
import { KARATS, type Karat, type PublicJob } from "@/lib/types";
import { prepareImage, send } from "../client";

/** A factory's casting problem on these files → a field report the engine learns from (issue #133). */
export function ReportProblem({ job }: { job: PublicJob }) {
  const [category, setCategory] = useState("");
  const [karat, setKarat] = useState<Karat>(job.choices?.karat ?? "18k");
  const [part, setPart] = useState("");
  const [printer, setPrinter] = useState("");
  const [text, setText] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState((job.field_reports?.length ?? 0) > 0);
  const ring = (job.analysis?.piece_type ?? job.piece_type) === "ring";
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { report_id } = await send<{ report_id: string }>(`/api/jobs/${job.id}/report`, { category, karat, part, printer, text });
      // one at a time and shrunk: together, phone photos are more than one request may carry
      for (const photo of photos) {
        const form = new FormData();
        form.set("photo", await prepareImage(photo));
        await send(`/api/jobs/${job.id}/report/${report_id}/photos`, form);
      }
      setSent(true);
      setCategory("");
      setText("");
      setPhotos([]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <details className="report" data-testid="report-problem">
      <summary>Report a casting problem</summary>
      {sent && (
        <div className="notice" role="status" data-testid="report-sent">
          Thank you. Your report is with us: we compare the problem with your file and use it to improve every future design.
        </div>
      )}
      <form onSubmit={submit}>
        <label className="label" htmlFor="report-category">What went wrong?</label>
        <select id="report-category" value={category} onChange={(e) => setCategory(e.target.value)} required>
          <option value="">Choose…</option>
          {Object.entries(REPORT_CATEGORIES).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
        <label className="label" htmlFor="report-karat">Gold that was cast</label>
        <select id="report-karat" value={karat} onChange={(e) => setKarat(e.target.value as Karat)}>
          {KARATS.map((k) => (
            <option key={k} value={k}>{KARAT_INFO[k].title}</option>
          ))}
        </select>
        <label className="label" htmlFor="report-part">Where on the piece? (optional)</label>
        <select id="report-part" value={part} onChange={(e) => setPart(e.target.value)}>
          <option value="">Not sure</option>
          {REPORT_PARTS.filter((p) => ring || p !== "shank").map((p) => (
            <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)}</option>
          ))}
        </select>
        <label className="label" htmlFor="report-printer">Printer and resin (optional)</label>
        <input id="report-printer" type="text" value={printer} onChange={(e) => setPrinter(e.target.value)} maxLength={120} placeholder="For example: Asiga Max, castable wax resin" />
        <label className="label" htmlFor="report-photos">Photos of the problem (up to 4)</label>
        <input id="report-photos" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(e) => setPhotos(Array.from(e.target.files ?? []).slice(0, 4))} />
        <label className="label" htmlFor="report-text">Anything else? (optional)</label>
        <textarea id="report-text" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="What the factory saw, and where." />
        {error && <div className="error" role="alert">{error}</div>}
        <div className="actions">
          <button className="btn btn-gold" type="submit" disabled={busy || !category}>
            {busy ? "Sending…" : "Send report"}
          </button>
        </div>
      </form>
    </details>
  );
}
