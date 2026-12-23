// Drafts for the founder and a lawyer (WB-09). Not linked anywhere and not served on the live site; /terms and
// /privacy keep their placeholders until the text is decided.
import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { DRAFTS } from "./text";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Draft", robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ name: string }> }) {
  const draft = DRAFTS[(await params).name];
  if (!draft || process.env.VERCEL_ENV === "production") notFound();
  return (
    <div className="container narrow">
      <div className="card">
        <p className="notice" role="note">DRAFT. Not in force, not legal advice. The founder and a lawyer decide.</p>
        <h1 style={{ fontFamily: "var(--serif)", fontWeight: 500 }}>{draft.title}</h1>
        {draft.sections.map((s) => (
          <section key={s.heading} className="section">
            <h2>{s.heading}</h2>
            {s.text.map((t) => <p key={t}>{t}</p>)}
            {s.open?.map((q) => <p key={q} className="hint"><strong>To decide:</strong> {q}</p>)}
          </section>
        ))}
      </div>
    </div>
  );
}
