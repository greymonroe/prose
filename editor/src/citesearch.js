// Searching references, as Insert Citation searches them (the same rules as citations.py's
// match_score, which searches Zotero, Paperpile and .bib files; this searches the document's own
// references): every word typed has to be in the entry somewhere, in any order, part of a word too
// ("polyp" finds polyploidy), without accents ("Muller" finds Müller, "Bradai" Bradaï), in an
// author's name (any author's, given names too), the title, the year, the journal, the DOI or the
// citation key. "et al.", "and", commas and the like don't get in the way ("Smith et al., 2020").
// The best matches come first: a surname or a whole word before a word's start before a part of one.

const FOLD = { "ß": "ss", "æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe", "ø": "o", "Ø": "o", "ł": "l", "Ł": "l",
  "đ": "d", "Đ": "d", "ð": "d", "þ": "th", "ı": "i", "'": "", "’": "", "‘": "", "ʼ": "", "`": "", "´": "" };
const FOLD_RE = new RegExp(`[${Object.keys(FOLD).join("")}]`, "g");
const FILLER = new Set(["et", "al", "and", "eg", "see", "cf"]);
const DOI = /\b(10\.\d{4,9}\/\S+)/i;
// (each field's weight: a whole word, a word's start, a part of a word)
const WEIGHTS = { name: [12, 8, 2], given: [5, 4, 1], year: [10, 0, 0], title: [6, 4, 2], journal: [4, 3, 1],
  key: [5, 4, 2], doi: [6, 6, 3], other: [2, 1, 1] };

// Text as searching compares it: lower case, no accents, apostrophes out (D’Amico = DAmico)
export function fold(s) {
  return String(s ?? "").replace(FOLD_RE, (c) => FOLD[c]).normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(FOLD_RE, (c) => FOLD[c]);
}

const words = (s) => fold(s).match(/[\p{L}\p{N}]+/gu) || [];

// A search's words (folded, the fillers left out) and a DOI in it; null for nothing to find
export function parseQuery(q) {
  q = String(q || "").trim();
  if (!q) return null;
  const m = DOI.exec(q);
  if (m) return { doi: fold(m[1]).replace(/[.,;)]+$/, ""), words: [] };
  let ws = words(q).filter((w) => !FILLER.has(w));
  if (!ws.length) ws = words(q);
  return ws.length ? { doi: null, words: ws } : null;
}

const PREPARED = new WeakMap();   // (each entry's words, worked out once)

// An entry's words by field (CSL JSON)
function fieldsOf(item) {
  let got = PREPARED.get(item);
  if (got) return got;
  const names = [], given = [];
  for (const a of [...(item.author || []), ...(item.editor || [])]) {
    if (!a || typeof a !== "object") continue;
    const ws = words([a["non-dropping-particle"], a.family, a.literal].filter(Boolean).join(" "));
    names.push(...ws);
    if (ws.length > 1) names.push(ws.join(""));   // (Sánchez-Romero as one word too)
    given.push(...words(a.given || ""));
  }
  const parts = item.issued && item.issued["date-parts"];
  let year = parts && parts[0] && parts[0][0] ? String(parts[0][0]) : "";
  if (!year && item.issued) year = (String(item.issued.raw || item.issued.literal || "").match(/\d{4}/) || [""])[0];
  const kw = Array.isArray(item.keyword) ? item.keyword.join(" ") : item.keyword || "";
  got = [
    ["name", names], ["given", given], ["year", year ? [year] : []],
    ["title", words(`${item.title || ""} ${item["title-short"] || ""}`)],
    ["journal", words(["container-title", "container-title-short", "collection-title", "event-title"].map((k) => item[k] || "").join(" "))],
    ["key", [...words(item.id || ""), fold(item.id || "")]],
    ["doi", item.DOI ? [fold(item.DOI)] : []],
    ["other", words(`${kw} ${item.PMID || ""} ${item.publisher || ""}`)],
  ];
  PREPARED.set(item, got);
  return got;
}

// How well an entry (CSL JSON) matches a search (parseQuery's, or its text): 0 for not at all
export function matchScore(query, item) {
  if (typeof query === "string") query = parseQuery(query);
  if (!query || !item || typeof item !== "object") return 0;
  const fields = fieldsOf(item);
  if (query.doi) {
    const doi = (fields.find(([f]) => f === "doi")[1] || [])[0] || "";
    return doi && (doi === query.doi || doi.includes(query.doi)) ? 50 : 0;
  }
  let total = 0;
  for (const w of query.words) {
    let best = 0;
    for (const [field, ws] of fields) {
      const [whole, start, part] = WEIGHTS[field];
      for (const x of ws) {
        const got = x === w ? whole : x.startsWith(w) ? start : x.includes(w) ? part : 0;
        if (got > best) best = got;
      }
    }
    if (!best) return 0;
    total += best;
  }
  return total;
}

// The entries that match, the best first (in their own order where they match as well): [item]
export function searchEntries(q, items, limit = Infinity) {
  const query = parseQuery(q);
  if (!query) return items.slice(0, limit);
  return items.map((it, i) => [matchScore(query, it), i, it]).filter(([s]) => s > 0)
    .sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, limit).map(([, , it]) => it);
}

// The same paper: the same DOI, else the same title (folded) and year: a library's entry already
// among the document's references is shown once, as the document's
export function samePaper(a, b) {
  if (!a || !b) return false;
  if (a.DOI && b.DOI) return fold(a.DOI) === fold(b.DOI);
  const year = (x) => (x.issued && x.issued["date-parts"] && x.issued["date-parts"][0] ? String(x.issued["date-parts"][0][0]) : "");
  const t = (x) => words(x.title || "").join(" ");
  return !!t(a) && t(a) === t(b) && year(a) === year(b);
}
