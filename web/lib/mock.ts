// Fake engine outputs so the whole flow runs without the real job (ENGINE_MODE=mock). Everything here is
// clearly labelled as a preview; nothing from it should ever reach a paying customer in production.
import "server-only";
import { sizeLabel } from "./sizes";
import type { Analysis, BuildResult, GoldColour, Job, Karat, Variation, WeightTable } from "./types";

// knowledge/expert/gold_production/engine_defaults.yaml (yellow gold)
const DENSITY: Record<Karat, number> = { "14k": 13.07, "18k": 15.5, "21k": 17.06, "22k": 17.8 };
const OTHER_COLOURS: Partial<Record<GoldColour, [string, string]>> = { white: ["#f4f4f2", "#8f9296"], rose: ["#f3c1a5", "#a8583a"] };
const GOLD: Record<Karat, [string, string]> = {
  "14k": ["#f3dc9c", "#a8823a"],
  "18k": ["#f6d77a", "#a77a22"],
  "21k": ["#f8cf5f", "#a66f12"],
  "22k": ["#fbcb4f", "#a8650a"],
};

type MockFile = { name: string; data: Buffer; contentType: string };
const svgFile = (name: string, svg: string): MockFile => ({ name, data: Buffer.from(svg), contentType: "image/svg+xml" });

function weights(job: Job): WeightTable {
  const piece = job.analysis?.piece_type ?? job.piece_type;
  const vol: Record<string, number> = { ring: 300, bracelet: 900, bangle: 1300, necklace: 1100, pendant: 220, earrings: 260, anklet: 600 };
  const v = vol[piece] ?? 300;
  const out: WeightTable = {};
  for (const k of Object.keys(DENSITY) as Karat[]) {
    const rec = (v * DENSITY[k]) / 1000;
    const light = rec * 0.68;
    const r1 = (x: number) => Math.round(x * 10) / 10;
    out[k] = {
      recommended: { g: r1(rec), lo: r1(rec * 0.8), hi: r1(rec * 1.25) },
      lightest: { g: r1(light), lo: r1(light * 0.8), hi: r1(light * 1.25) },
    };
  }
  return out;
}

function ringSvg(angle: number, karat: Karat, label: string, stone: string | null, colour: GoldColour | null, variant = 0): string {
  const [hi, lo] = (colour && OTHER_COLOURS[colour]) || GOLD[karat];
  const tilt = Math.cos((angle * Math.PI) / 180);
  const ry = 34 + 52 * Math.abs(Math.sin((angle * Math.PI) / 180 + 0.4));
  const stoneFill = stone && /ruby|sapph|emerald|colou?r/i.test(stone) ? "#c2185b" : "#e8f4ff";
  const head = stone
    ? `<g transform="translate(200 ${118 - 18 * tilt})"><polygon points="-26,0 0,-30 26,0 0,22" fill="${stoneFill}" stroke="#9fb3c8" stroke-width="2"/><polygon points="-26,0 0,-30 26,0" fill="#fff" opacity=".55"/>${[-22, 22, -10, 10].map((x) => `<rect x="${x - 3}" y="-8" width="6" height="22" rx="3" fill="url(#g)"/>`).join("")}</g>`
    : `<ellipse cx="200" cy="${120 - 14 * tilt}" rx="34" ry="14" fill="url(#g)" stroke="${lo}"/>`;
  const pattern = variant
    ? Array.from({ length: 10 }, (_, i) => `<circle cx="${110 + i * 20}" cy="${200 + 30 * Math.sin(i / 1.6)}" r="${2 + (variant % 3)}" fill="#fff" opacity=".7"/>`).join("")
    : "";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 320" width="800" height="640">
<defs><radialGradient id="bg" cx="50%" cy="40%" r="75%"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#e9e4dc"/></radialGradient>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${hi}"/><stop offset=".5" stop-color="#fff6d8"/><stop offset="1" stop-color="${lo}"/></linearGradient></defs>
<rect width="400" height="320" fill="url(#bg)"/>
<ellipse cx="200" cy="292" rx="120" ry="12" fill="#000" opacity=".08"/>
<ellipse cx="200" cy="190" rx="96" ry="${ry}" fill="none" stroke="url(#g)" stroke-width="20"/>
<ellipse cx="200" cy="190" rx="96" ry="${ry}" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="3"/>
${pattern}${head}
<text x="16" y="306" font-family="system-ui,sans-serif" font-size="12" fill="#8a7f70">PREVIEW (test engine) · ${label}</text>
</svg>`;
}

function torusStl(innerDiameter: number): string {
  const R = innerDiameter / 2 + 1.0;
  const r = 1.0;
  const N = 48;
  const M = 16;
  const p = (i: number, j: number) => {
    const u = (2 * Math.PI * i) / N;
    const v = (2 * Math.PI * j) / M;
    return [(R + r * Math.cos(v)) * Math.cos(u), r * Math.sin(v), (R + r * Math.cos(v)) * Math.sin(u)];
  };
  const f = (a: number[]) => a.map((x) => x.toFixed(4)).join(" ");
  const lines = ["solid mock_ring"];
  for (let i = 0; i < N; i++)
    for (let j = 0; j < M; j++) {
      const a = p(i, j), b = p(i + 1, j), c = p(i + 1, j + 1), d = p(i, j + 1);
      for (const [x, y, z] of [[a, c, b], [a, d, c]])
        lines.push(`facet normal 0 0 0`, ` outer loop`, `  vertex ${f(x)}`, `  vertex ${f(y)}`, `  vertex ${f(z)}`, ` endloop`, `endfacet`);
    }
  lines.push("endsolid mock_ring");
  return lines.join("\n");
}

/** A minimal, valid one-page PDF with plain text lines. */
export function simplePdf(lines: string[]): Buffer {
  const esc = (s: string) => s.replace(/[^\x20-\x7e]/g, "?").replace(/([\\()])/g, "\\$1");
  const text = lines.map((l, i) => `BT /F1 ${i === 0 ? 18 : 11} Tf 56 ${780 - i * 22} Td (${esc(l)}) Tj ET`).join("\n");
  const objs = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    `<< /Length ${Buffer.byteLength(text)} >>\nstream\n${text}\nendstream`,
  ];
  let out = "%PDF-1.4\n";
  const offsets: number[] = [];
  objs.forEach((o, i) => {
    offsets.push(Buffer.byteLength(out));
    out += `${i + 1} 0 obj\n${o}\nendobj\n`;
  });
  const xref = Buffer.byteLength(out);
  out += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n${offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("")}`;
  out += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(out, "latin1");
}

export function mockResult(job: Job): { result: Record<string, unknown>; files: MockFile[] } {
  const stage = job.stage;
  if (stage === "analyze") {
    if (job.piece_type === "auto") return { result: {}, files: [] }; // the mock sees nothing: the customer is asked
    const piece = job.piece_type;
    const a: Analysis = {
      piece_type: piece,
      summary: `A ${piece} with one round centre stone in a four-prong setting.`,
      has_stones: true,
      gold_colour: "yellow",
      stone_options: [
        { stone_type: "cz", name: "Cubic zirconia", recommended: true, fits_as_photographed: true, price_tier: "$", pros: ["Looks like diamond", "Very affordable", "Can be cast in place"], cons: ["Can get scratched over years"], cast_in_place: "all" },
        { stone_type: "moissanite", name: "Moissanite", fits_as_photographed: true, price_tier: "$$", pros: ["Extra sparkle", "Nearly as hard as diamond"], cons: ["Costs more than CZ"], cast_in_place: "all" },
        { stone_type: "lab_diamond", name: "Lab-grown diamond", fits_as_photographed: true, price_tier: "$$$", pros: ["A real diamond, made in a lab"], cons: ["Higher price"], cast_in_place: "all" },
        { stone_type: "diamond", name: "Natural diamond", fits_as_photographed: true, price_tier: "$$$$", pros: ["Mined diamond, keeps value best"], cons: ["Most expensive"], cast_in_place: "all" },
      ],
      weights: weights(job),
    };
    return { result: a, files: [] };
  }
  const karat = job.choices?.karat ?? "18k";
  const stone = job.choices?.stone_type ?? null;
  const colour = job.choices?.gold_colour ?? null;
  if (stage === "variations") {
    const titles = ["Pavé shoulders", "Twisted band", "Hidden halo"];
    const variations: Variation[] = titles.map((t, i) => ({
      id: `v${i + 1}`,
      title: t,
      description: ["Small stones down both sides of the band", "The band turns gently as it reaches the stone", "A ring of tiny stones under the main stone"][i],
      image: `variation_v${i + 1}.svg`,
    }));
    return {
      result: { variations },
      files: variations.map((v, i) => svgFile(v.image, ringSvg(30, karat, v.title, stone, colour, i + 1))),
    };
  }
  const angles = [0, 45, 90, 135, 180, 225, 270, 315];
  const names = ["Front", "Front right", "Side", "Back right", "Back", "Back left", "Top", "Three quarter"];
  const variant = Number(job.choices?.variation_id?.slice(1) ?? 0);
  const renders = angles.map((a, i) => svgFile(`render_${String(i + 1).padStart(2, "0")}.svg`, ringSvg(a, karat, names[i], stone, colour, variant)));
  const d = job.size.kind === "ring" ? job.size.inner_diameter_mm : 17.3;
  const w = weights(job)[karat]?.[job.choices?.weight_version ?? "recommended"];
  const pdf = simplePdf([
    "Factory spec sheet (PREVIEW - test engine)",
    `Design ${job.ref.slice(0, 8)}`,
    `Piece: ${job.analysis?.piece_type ?? job.piece_type}`,
    `Size: ${sizeLabel(job.size)}`,
    `Gold: ${karat} ${colour ?? "yellow"}`,
    `Version: ${job.choices?.weight_version ?? "recommended"} - about ${w?.g ?? "?"} g`,
    `Stones: ${stone ?? "none"}`,
    "This is a test file from the preview engine, not a production design.",
  ]);
  const build: BuildResult & { changes: { text: string; applied: boolean }[] } = {
    changes: job.change_requests.slice(-1).map((c) => ({ text: c.text, applied: true })),
    renders: renders.map((r) => r.name),
    weights: weights(job),
    deliverables: { stl: "design_metal.stl", "3dm": "design.3dm", pdf: "spec_sheet.pdf" },
    checks: { castable: true, renders_deliverable: true, notes: ["Preview engine: checks are simulated"] },
  };
  return {
    result: build,
    files: [
      ...renders,
      { name: "design_metal.stl", data: Buffer.from(torusStl(d)), contentType: "model/stl" },
      { name: "design.3dm", data: Buffer.from("MOCK 3DM placeholder from the preview engine. The real engine writes a Rhino 3DM.\n"), contentType: "model/vnd.3dm" },
      { name: "spec_sheet.pdf", data: pdf, contentType: "application/pdf" },
    ],
  };
}
