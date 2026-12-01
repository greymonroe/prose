// Words in the text: the word around a position (for spelling and the thesaurus), and the words
// either side of a stretch (the thesaurus's word forms and its usage in papers)

// The word around a position: {from, to, text}, or null
export function wordAt(state, pos) {
  const $p = state.doc.resolve(pos);
  if (!$p.parent.isTextblock) return null;
  const ch = (p) => state.doc.textBetween(p, p + 1, "", "￼");
  const inWord = (c) => /[\p{L}\p{N}'’]/u.test(c);
  let from = pos, to = pos;
  while (from > $p.start() && inWord(ch(from - 1))) from--;
  while (to < $p.end() && inWord(ch(to))) to++;
  const text = state.doc.textBetween(from, to, "", "").replace(/^['’]+|['’]+$/g, "");
  if (text.length < 2 || !/\p{L}/u.test(text)) return null;
  const lead = state.doc.textBetween(from, to, "", "").search(/[^'’]/);
  return { from: from + lead, to: from + lead + text.length, text };
}

// The word before and the word after a stretch, in its paragraph (lower case; null at an edge or
// across punctuation other than a hyphen)
export function neighbours(state, from, to) {
  const $f = state.doc.resolve(from);
  if (!$f.parent.isTextblock) return { left: null, right: null };
  const before = state.doc.textBetween($f.start(), from, " ", "￼");
  const after = state.doc.textBetween(to, $f.end(), " ", "￼");
  const l = /([\p{L}\p{N}][\p{L}\p{N}'’-]*)\s+$/u.exec(before);
  const r = /^\s+([\p{L}\p{N}][\p{L}\p{N}'’-]*)/u.exec(after);
  return { left: l ? l[1].toLowerCase() : null, right: r ? r[1].toLowerCase() : null };
}

// What the thesaurus looks up at the cursor: the selection (a term of a few words), else the word
export function lookupTarget(state, pos = null) {
  const { from, to, empty } = state.selection;
  if (!empty && pos === null) {
    const text = state.doc.textBetween(from, to, " ", "").trim();
    if (text && text.length <= 60 && !text.includes("\n")) return { from, to, text, ...neighbours(state, from, to) };
  }
  const w = wordAt(state, pos ?? from);
  return w ? { ...w, ...neighbours(state, w.from, w.to) } : null;
}

// Synonyms for a quick list (the right-click menu): the first two of each group of each sense, so
// the list spans the word's meanings, then the rest; no repeats
export function quickSynonyms(result, max = 10) {
  if (!result || !result.found) return [];
  const out = [], seen = new Set([String(result.word).toLowerCase()]);
  const take = (syn) => { const k = syn.text.toLowerCase(); if (!seen.has(k) && out.length < max) { seen.add(k); out.push(syn); } };
  for (const s of result.senses.slice(0, 3)) for (const g of s.groups) for (const syn of g.slice(0, 2)) take(syn);
  for (const s of result.senses) for (const g of s.groups) for (const syn of g) take(syn);
  return out;
}
