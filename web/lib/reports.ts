// Factory casting reports on a delivered order (PLAN Phase 6.3, issue #133). Each report is stored next to the
// order and opens a GitHub issue labelled `field-report`; .github/workflows/field-report.yml then re-checks the
// delivered file (engine/field_report.py). The issue carries the order id, the category and signed photo links,
// and no customer PII. Keep CATEGORIES and PARTS in sync with engine/field_report.py.
import "server-only";
import { REPORT_CATEGORIES, REPORT_PARTS } from "./copy";
import type { FieldReport, Job } from "./types";

export { REPORT_CATEGORIES as CATEGORIES, REPORT_PARTS as PARTS } from "./copy";
export type Category = keyof typeof REPORT_CATEGORIES;
export type Part = (typeof REPORT_PARTS)[number];
export const isCategory = (c: string): c is Category => Object.hasOwn(REPORT_CATEGORIES, c);

export const MAX_PHOTOS = 4;
export const MAX_PHOTO_BYTES = 8 * 1024 * 1024;
export const MAX_REPORTS = 5;
export const PHOTO_LINK_TTL = 14 * 24 * 3600; // the workflow and a person reading the issue have two weeks

export type { FieldReport };

/** The issue body: a plain summary plus the one ```json block engine/field_report.py parses. */
export function issueBody(job: Job, r: FieldReport, photoUrls: string[]): string {
  const data = {
    job_id: job.id,
    report_id: r.id,
    category: r.category,
    karat: r.karat,
    printer: r.printer ?? null,
    part: r.part ?? null,
    piece: job.analysis?.piece_type ?? (job.piece_type === "auto" ? null : job.piece_type),
    target_id_mm: job.size.kind === "ring" ? job.size.inner_diameter_mm : null,
    photos: photoUrls,
    text: r.text ?? "",
  };
  return [
    `A factory reported a casting problem on a delivered order.`,
    ``,
    `- Category: **${isCategory(r.category) ? REPORT_CATEGORIES[r.category] : r.category}**`,
    `- Karat cast: ${r.karat}${r.printer ? ` · printer/resin: ${r.printer}` : ""}${r.part ? ` · part: ${r.part}` : ""}`,
    `- Photos: ${photoUrls.length} (signed links, valid 14 days)`,
    ``,
    `The \`field-report\` workflow re-checks the delivered file and comments here.`,
    ``,
    `<!-- field-report -->`,
    "```json",
    JSON.stringify(data, null, 1),
    "```",
    ``,
  ].join("\n");
}

/** Open the `field-report` issue (needs GITHUB_TOKEN with Issues: write). Without a token: "mock". */
export async function openIssue(job: Job, r: FieldReport, photoUrls: string[]): Promise<number | "mock"> {
  if (!process.env.GITHUB_TOKEN) return "mock";
  const repo = process.env.GITHUB_REPO || "ahmadmhdnabilalzain-bot/jewelrycad-hybrid";
  const res = await fetch(`https://api.github.com/repos/${repo}/issues`, {
    method: "POST",
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${process.env.GITHUB_TOKEN}`,
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      title: `field report: ${r.category} on job ${job.id.slice(0, 8)}`,
      body: issueBody(job, r, photoUrls),
      labels: ["field-report"],
    }),
  });
  if (!res.ok) throw new Error("We couldn't send your report right now. Please try again in a minute.");
  return ((await res.json()) as { number: number }).number;
}
