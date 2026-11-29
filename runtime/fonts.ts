// Font faces from the file names in a public fonts/ folder. Two naming schemes:
//   fontsource: <family words>-<subset words>-<weight>-<normal|italic>, e.g. roboto-mono-latin-ext-400-italic.woff2
//   foundry:    <Family>-<Style>, e.g. Inter-SemiBold.ttf, NotoSans-BoldItalic.otf, Roboto-Mono-Regular.ttf
// The family is the words with spaces ("Roboto Mono", "Noto Sans"); a face is also declared under the name as written
// in the file ("NotoSans", "Roboto-Mono") when that differs, so either spelling in a program finds it.
// One file per family, weight and style: the browser uses the last @font-face of equal descriptors whole, so subsets
// cannot stack without unicode-range, which a file name does not give. The latin subset wins over other subsets, then
// woff2, woff, otf, ttf.

export type Face = { family: string; aliases: string[]; weight: number; style: string; url: string };

const WEIGHTS: Record<string, number> = { thin: 100, hairline: 100, extralight: 200, ultralight: 200, light: 300, regular: 400, normal: 400, book: 400, roman: 400, medium: 500, semibold: 600, demibold: 600, bold: 700, extrabold: 800, ultrabold: 800, black: 900, heavy: 900 };
const SUBSETS = new Set(["latin", "ext", "cyrillic", "greek", "vietnamese", "math", "symbols", "hebrew", "arabic", "devanagari", "thai", "japanese", "korean", "chinese", "simplified", "traditional", "hk", "emoji", "all"]);
const EXT_RANK: Record<string, number> = { woff2: 0, woff: 1, otf: 2, ttf: 3 };
const words = (s: string) => s.replace(/([a-z])([A-Z])/g, "$1 $2").split(/[-_ ]+/).filter(Boolean);
const title = (w: string[]) => w.map((x) => x.charAt(0).toUpperCase() + x.slice(1)).join(" ");

/** One face per file name, or null when the name says no weight. `subset` is "" for a foundry file. */
export const parseFontName = (name: string): (Omit<Face, "url" | "aliases"> & { written: string; subset: string; ext: string }) | null => {
  const m = /^(.+)\.(woff2|woff|otf|ttf)$/i.exec(name); if (!m) return null;
  const base = m[1], ext = m[2].toLowerCase();
  const fs = /^(.+)-(\d{3})-(normal|italic)$/i.exec(base);
  if (fs) {
    const toks = fs[1].toLowerCase().split("-");
    let k = toks.length; while (k > 1 && SUBSETS.has(toks[k - 1])) k--;
    return { family: title(toks.slice(0, k)), written: toks.slice(0, k).join("-"), subset: toks.slice(k).join("-"), weight: +fs[2], style: fs[3].toLowerCase(), ext };
  }
  const ff = /^(.+?)[-_ ]([A-Za-z]+?)(Italic|Oblique)?$/.exec(base);
  if (!ff) return null;
  const st = ff[2].toLowerCase(), italic = !!ff[3] || st === "italic" || st === "oblique";
  const weight = WEIGHTS[st] ?? (italic && (st === "italic" || st === "oblique") ? 400 : 0);
  if (!weight) return null;
  return { family: title(words(ff[1])), written: ff[1], subset: "", weight, style: italic ? "italic" : "normal", ext };
};

export const facesOf = (names: string[]): Face[] => {
  const out = new Map<string, Face & { rank: number }>();
  for (const n of [...names].sort()) {
    const p = parseFontName(n); if (!p) continue;
    const rank = (p.subset === "" || p.subset === "latin" ? 0 : 10) + EXT_RANK[p.ext];
    const key = `${p.family.toLowerCase()}|${p.weight}|${p.style}`, prev = out.get(key);
    const aliases = [...new Set([...(prev?.aliases ?? []), ...(p.written.toLowerCase() !== p.family.toLowerCase() ? [p.written] : [])])];
    if (!prev || rank < prev.rank) out.set(key, { family: p.family, aliases, weight: p.weight, style: p.style, url: `/fonts/${n}`, rank });
    else prev.aliases = aliases;
  }
  return [...out.values()].map(({ rank: _r, ...f }) => f);
};

export const fontCss = (faces: Face[]) => faces.flatMap((f) => [f.family, ...f.aliases].map((fam) =>
  `@font-face{font-family:"${fam}";src:url(${f.url});font-weight:${f.weight};font-style:${f.style};font-display:block}`)).join("\n");
