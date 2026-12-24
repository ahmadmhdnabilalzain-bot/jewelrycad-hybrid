import Link from "next/link";
import { FILE_INFO, formatBytes, formatGrams, WEIGHT_INFO } from "@/lib/copy";
import { WEIGHT_VERSIONS, type PublicFile, type PublicJob } from "@/lib/types";
import { fileUrl } from "../client";
import { ReportProblem } from "./ReportProblem";
import { Support } from "./Support";

export function Downloads({ job }: { job: PublicJob }) {
  const build = job.build;
  const weights = build?.weights?.[job.choices?.karat ?? "18k"];
  // one set of files per weight that was made; a design of the older kind has one set
  const sets = build?.versions
    ? WEIGHT_VERSIONS.flatMap((v) => {
        const files = build.versions?.[v];
        const g = weights?.[v];
        const title = `${WEIGHT_INFO[v].title}${g ? ` · ${formatGrams(g).replace("≈ ", "")}` : ""}`;
        return files ? [{ id: `${v}-`, title, files }] : [];
      })
    : [{ id: "", title: null, files: build?.deliverables ?? {} }];
  const all: PublicFile[] = [...sets.flatMap((s) => Object.values(s.files)), ...(build?.factory_page ? [build.factory_page] : [])];
  const fingerprints = all.filter((f) => f.sha256);
  const link = (f: PublicFile, testId: string, title: string, sub: string) => (
    <a key={f.name} className="download" href={fileUrl(job, f.name)} download data-testid={testId}>
      <span>
        <strong>{title}</strong>
        <small>{sub}</small>
      </span>
      <span style={{ whiteSpace: "nowrap" }}>{formatBytes(f.size)} <span aria-hidden="true">↓</span></span>
    </a>
  );
  return (
    <section className="card">
      <h2>Your files are ready</h2>
      <p className="lead">Send these to any gold factory. Keep this page&apos;s link to download them again.</p>
      {sets.map((set) => (
        <div key={set.id}>
          {set.title && <h3>{set.title}</h3>}
          <div className="downloads">
            {(["stl", "3dm", "pdf"] as const).map((k) => set.files[k] && link(set.files[k], `download-${set.id}${k}`, FILE_INFO[k].title, FILE_INFO[k].sub))}
          </div>
        </div>
      ))}
      {build?.factory_page && (
        <div className="downloads" style={{ marginTop: 16 }}>{link(build.factory_page, "download-factory", "Page for your factory", "What to print it on and how to cast it")}</div>
      )}
      {fingerprints.length > 0 && (
        <details className="guide">
          <summary>Did a file arrive complete?</summary>
          <p className="hint">Your factory can compare the size above, or the file&apos;s SHA-256 code:</p>
          {fingerprints.map((f) => <p key={f.name} className="hint" style={{ wordBreak: "break-all" }}>{f.name}<br /><code>{f.sha256}</code></p>)}
        </details>
      )}
      <div className="actions">
        <Link className="btn btn-ghost" href="/">Design another piece</Link>
      </div>
      <Support job={job} />
      <ReportProblem job={job} />
    </section>
  );
}
