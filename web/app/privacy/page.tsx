import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy Policy" };

// Placeholder: legal pages are deferred by the founder (ledger #20/#21) and must be reviewed by a lawyer before launch.
export default function Page() {
  return (
    <div className="container narrow">
      <div className="card">
        <h1 style={{ fontFamily: "var(--serif)", fontWeight: 500 }}>Privacy Policy</h1>
        <p className="lead">This page is being prepared and will be published before launch.</p>
      </div>
    </div>
  );
}
