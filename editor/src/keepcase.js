// Keep capitals (Find and Replace): the replacement takes the capitals of the text it replaces, as
// Word's Replace does, but leaves acronyms, gene symbols and other words with capitals of their own
// as typed. Only the capitalisation of letters changes: never the spelling, and never the length
// (so formatting, tracked changes and comment anchors on the replacement land where they would have).
//
//   found "Gene", typed "locus"            → "Locus"   (found starts with a capital)
//   found "gene", typed "Locus"            → "locus"   (found starts lower case; an ordinary word)
//   found "gene", typed "DNA" / "iPhone"   → as typed  (acronym, or capitals inside the word)
//   found "GENE", searched "gene", "locus" → "LOCUS"   (found in capitals, searched in lower case)
//   found "DNA", searched "DNA", "RNA-seq" → as typed  (searched in capitals: an acronym)
//   one letter found, or none              → as typed

const CASED = /[\p{Lu}\p{Ll}\p{Lt}]/u;
const UPPER = /[\p{Lu}\p{Lt}]/u;
const LOWER = /\p{Ll}/u;
const ALNUM = /[\p{L}\p{N}]/u;
// (a word: letters, accents, digits, hyphens and apostrophes; "RNA-seq", "Hi-C", "5'" are one word each)
const WORDCH = /[\p{L}\p{M}\p{N}\-‐‑'’]/u;

// One character in capitals or lower case, only where that keeps it one character ("ß" stays "ß",
// not "SS"; "İ" stays "İ"), so nothing but the capitalisation changes
const up = (c) => { const u = c.toUpperCase(); return [...u].length === 1 ? u : c; };
const down = (c) => { const l = c.toLowerCase(); return [...l].length === 1 ? l : c; };

// Where a text's first word starts: its first letter or digit, after any opening quotes or brackets
function lead(chars) {
  const i = chars.findIndex((c) => ALNUM.test(c));
  return i;
}

// The first word of a text (from lead), as characters
function firstWord(chars, i) {
  let j = i;
  while (j < chars.length && WORDCH.test(chars[j])) j++;
  return chars.slice(i, j);
}

// Whether the search as typed has any lower-case letters (wildcards and regular expressions: not
// counting \d \b \p{…} and the like, or the letters inside [a-z])
export function typedLower(query, mode = "plain") {
  let q = String(query || "");
  if (mode === "regex" || mode === "wildcards") {
    q = q.replace(/\\[pPu]\{[^}]*\}/g, "").replace(/\\./g, "").replace(/\[[^\]]*\]/g, "");
  }
  return LOWER.test(q);
}

// What goes in for a match found as `found`, with Keep capitals on (`typed`: the replacement as
// typed, after any groups were put in; `query`/`mode`: the search, for capitals found in a heading)
export function keepCase(found, typed, { query = "", mode = "plain" } = {}) {
  if (!typed || !found) return typed;
  const f = [...String(found)];
  const cased = f.filter((c) => CASED.test(c));
  if (cased.length < 2) return typed;   // (one letter found, or none: nothing to go by)
  const r = [...String(typed)];
  // Found in capitals: the replacement too, unless the search itself was typed in capitals (an acronym)
  if (!cased.some((c) => LOWER.test(c))) {
    return typedLower(query, mode) ? r.map(up).join("") : typed;
  }
  const fi = lead(f);
  if (fi < 0 || !CASED.test(f[fi])) return typed;   // (starts with a digit, or a letter without capitals)
  const ri = lead(r);
  if (ri < 0 || !CASED.test(r[ri])) return typed;   // (the replacement starts with a digit)
  const word = firstWord(r, ri);
  const rest = word.slice(1);
  if (UPPER.test(f[fi])) {
    // Found with a capital first letter ("Gene"): the replacement's first letter a capital, when
    // its first word is all lower case ("locus" → "Locus"; "mRNA", "iPhone", "eQTL" left as typed)
    if (!LOWER.test(r[ri]) || rest.some((c) => UPPER.test(c))) return typed;
    r[ri] = up(r[ri]);
    return r.join("");
  }
  // Found starting lower case ("gene"): the replacement's first letter lower case, only when its
  // first word is an ordinary capitalised word ("Locus" → "locus"; "DNA", "SNPs", "Hi-C", "B73",
  // "PacBio" left as typed)
  if (!UPPER.test(r[ri]) || rest.some((c) => UPPER.test(c)) || !rest.some((c) => LOWER.test(c))) return typed;
  r[ri] = down(r[ri]);
  return r.join("");
}
