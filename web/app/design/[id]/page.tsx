import type { Metadata } from "next";
import { DesignFlow } from "@/components/DesignFlow";

export const metadata: Metadata = { title: "Your design · Gold Design Studio", robots: { index: false } };

export default async function DesignPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="container narrow">
      <DesignFlow id={id} />
    </div>
  );
}
