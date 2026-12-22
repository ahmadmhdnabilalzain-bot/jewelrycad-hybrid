import Link from "next/link";
import { FILE_INFO, formatBytes } from "@/lib/copy";
import type { PublicJob } from "@/lib/types";
import { fileUrl } from "../client";
import { ReportProblem } from "./ReportProblem";
import { Support } from "./Support";

export function Downloads({ job }: { job: PublicJob }) {
  const files = job.build?.deliverables ?? {};
  const fingerprints = Object.values(files).filter((f) => f.sha256);
  return (
    <section className="card">
      <h2>Your files are ready</h2>
      <p className="lead">Send these to any gold factory. Keep this page&apos;s link to download them again.</p>
      <div className="downloads">
        {(["stl", "3dm", "pdf"] as const).map((k) => {
          const f = files[k];
          return f ? (
            <a key={k} className="download" href={fileUrl(job, f.name)} download data-testid={`download-${k}`}>
              <span>
                <strong>{FILE_INFO[k].title}</strong>
                <small>{FILE_INFO[k].sub}</small>
              </span>
              <span style={{ whiteSpace: "nowrap" }}>{formatBytes(f.size)} <span aria-hidden="true">↓</span></span>
            </a>
          ) : null;
        })}
      </div>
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
