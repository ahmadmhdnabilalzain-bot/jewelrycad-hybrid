"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PIECE_LABEL } from "@/lib/copy";
import { SizeInput, defaultSize, type SizeValue } from "./SizeInput";
import { sizeKind } from "@/lib/sizes";
import type { PieceType } from "@/lib/types";

const PIECES: PieceType[] = ["ring", "bracelet", "bangle", "necklace", "pendant", "earrings", "auto"];
const MAX_SIDE = 2048;

/** Shrink big phone photos in the browser so uploads stay small and fast. */
async function prepareImage(file: File): Promise<Blob> {
  if (file.size < 1.5 * 1024 * 1024 && ["image/jpeg", "image/png", "image/webp"].includes(file.type)) return file;
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, MAX_SIDE / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    canvas.getContext("2d")!.drawImage(bmp, 0, 0, canvas.width, canvas.height);
    const out = await new Promise<Blob | null>((r) => canvas.toBlob(r, "image/jpeg", 0.9));
    return out ?? file;
  } catch {
    return file;
  }
}

export function StartForm() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const [piece, setPiece] = useState<PieceType>("ring");
  const [size, setSize] = useState<SizeValue>(defaultSize("ring"));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const pick = (f: File | undefined | null) => {
    setError(null);
    if (!f) return;
    if (!f.type.startsWith("image/")) return setError("Please choose a photo (JPG, PNG or WebP).");
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };

  const choosePiece = (p: PieceType) => {
    setPiece(p);
    setSize(defaultSize(p));
  };

  const kind = sizeKind(piece);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return setError("Please add a photo of the jewelry first.");
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      const img = await prepareImage(file);
      fd.append("photo", img, img === file ? file.name : "photo.jpg");
      fd.append("piece_type", piece);
      fd.append("size", JSON.stringify(size));
      const res = await fetch("/api/jobs", { method: "POST", body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
      router.push(`/design/${data.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit} aria-label="Start a design">
      <div className="section">
        <span className="label" id="photo-label">1. Your photo</span>
        {preview ? (
          <div className="preview">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={preview} alt="Your jewelry photo" />
            <div>
              <div style={{ fontWeight: 600 }}>{file?.name}</div>
              <button type="button" className="btn btn-ghost" style={{ marginTop: 8 }} onClick={() => { setFile(null); setPreview(null); }}>
                Choose another photo
              </button>
            </div>
          </div>
        ) : (
          <label
            className={`dropzone${drag ? " drag" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files?.[0]); }}
          >
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#b0852b" strokeWidth="1.6" aria-hidden="true">
              <rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="12" cy="12" r="3.5" /><path d="M8 5l1.5-2h5L16 5" />
            </svg>
            <span className="big">Add a photo</span>
            <span className="hint">Tap to take or choose one. A clear, close photo works best: a screenshot is fine.</span>
            <input type="file" accept="image/jpeg,image/png,image/webp" aria-labelledby="photo-label" data-testid="photo-input" onChange={(e) => pick(e.target.files?.[0])} />
          </label>
        )}
      </div>

      <div className="section">
        <span className="label" id="piece-label">2. What is it?</span>
        <div className="chips" role="group" aria-labelledby="piece-label">
          {PIECES.map((p) => (
            <button key={p} type="button" className="chip" aria-pressed={piece === p} onClick={() => choosePiece(p)}>
              {PIECE_LABEL[p]}
            </button>
          ))}
        </div>
        {piece === "auto" && <p className="hint">No problem: we&apos;ll work it out from the photo and ask for the size after.</p>}
      </div>

      {(kind === "ring" || kind === "length") && (
        <div className="section">
          <span className="label">3. {kind === "ring" ? "Ring size" : "Length"}</span>
          <SizeInput piece={piece} value={size} onChange={setSize} />
        </div>
      )}

      {error && <div className="error" role="alert">{error}</div>}
      <div className="actions">
        <button className="btn btn-primary btn-block" type="submit" disabled={busy}>
          {busy ? "Uploading…" : "Start my design"}
        </button>
      </div>
      <p className="hint" style={{ textAlign: "center" }}>Free to try. You only pay $20 when you love the result.</p>
    </form>
  );
}
