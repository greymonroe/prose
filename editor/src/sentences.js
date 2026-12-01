// Where sentences end and start: for the long-sentence check, the "sentence starts with a capital"
// checks and capitals as you type (capitals.js). A full stop, ! or ? ends a sentence unless it
// belongs to an abbreviation that never ends one ("Fig.", "e.g.", "cf.", "sp."), an initial ("J. Smith",
// "A. thaliana") or a number (0.05). After a bracket, a symbol, a unit or capitals ("(Fig. 1A).",
// "SFL-1.", "37 °C.", "DNA.") it ends one as anywhere else. "et al.", "etc." and initials with full
// stops ("U.S.") end one only when the next word starts with a capital ("Smith et al. showed" goes on;
// "… in the U.S. The" doesn't). (Browser-free: the tests import it.)

// Abbreviations that are never the end of a sentence (lower case, without their full stop)
const NEVER = new Set(["fig", "figs", "eq", "eqs", "eqn", "eqns", "ref", "refs", "no", "nos", "vol", "vols", "pp", "cf", "vs", "viz",
  "approx", "ca", "c", "resp", "incl", "e.g", "i.e", "dr", "mr", "mrs", "ms", "prof", "st", "jr", "sr", "sp", "spp", "subsp", "ssp", "var",
  "cv", "cvs", "f", "suppl", "supp", "sect", "sec", "chap", "ch", "tab", "ed", "eds", "inc", "ltd", "co", "corp", "dept", "univ", "nr",
  "chr", "chrom", "aff"]);
// (ones that may end a sentence: only before a capital)
const MAYBE = new Set(["etc", "al", "et al"]);
const CLOSERS = "\"'”’)]}»";
const OPENERS = "\"'“‘([{«";
const SPACE = /[\s   ]/;

// What the full stop at s[i] is: "yes" (a sentence's end), "maybe" (one only before a capital) or
// "never"; ! and ? are always "yes"; an ellipsis "maybe"
export function stopKind(s, i) {
  const c = s[i];
  if (c === "!" || c === "?" || c === "‽") return "yes";
  if (c === "…") return "maybe";
  if (c !== ".") return "never";
  if (s[i - 1] === "." || s[i + 1] === ".") return "maybe";   // (...)
  // The word before it: back to a space, less any opening brackets and quotes
  let a = i;
  while (a > 0 && i - a < 60 && !SPACE.test(s[a - 1])) a--;   // (a word, not a whole run of text with no spaces)
  let word = s.slice(a, i);
  while (word && OPENERS.includes(word[0])) word = word.slice(1);
  if (!word) return "maybe";
  // (a closing bracket, quote, symbol, digit or unit before it: an ordinary end, "(Fig. 1A).", "37 °C.")
  if (/[^\p{L}.]$/u.test(word)) return "yes";
  const lower = word.toLowerCase();
  if (NEVER.has(lower)) return "never";
  // "et al." (the word before is "et")
  if (lower === "al" && /\bet\s$/i.test(s.slice(Math.max(0, a - 3), a))) return "maybe";
  if (MAYBE.has(lower)) return "maybe";
  // An initial: one capital ("J. Smith", "A. thaliana")
  if (/^\p{Lu}$/u.test(word)) return "never";
  // Initials with full stops: "U.S", "U.K", "a.m"
  if (/^(?:\p{L}\.)+\p{L}$/u.test(word)) return "maybe";
  return "yes";
}

// Whether a sentence ends at the full stop (or ! or ?) s[i]: by what it follows and what comes next
export function endsAt(s, i) {
  let j = i + 1;
  while (j < s.length && CLOSERS.includes(s[j])) j++;
  if (j < s.length && !SPACE.test(s[j])) return false;   // (0.05, e.g., example.com)
  const kind = stopKind(s, i);
  if (kind === "never") return false;
  if (j >= s.length) return true;
  while (j < s.length && SPACE.test(s[j])) j++;
  if (j >= s.length) return true;
  while (j < s.length && OPENERS.includes(s[j])) j++;
  const next = s[j] || "";
  if (kind === "maybe") return /\p{Lu}/u.test(next);
  return true;
}

// Each sentence in a text: [{start, end}] (end just after its closing punctuation and brackets)
export function sentences(s) {
  const out = [];
  let start = 0;
  for (let i = 0; i < s.length; i++) {
    if (!".!?‽…".includes(s[i])) continue;
    if (s[i] === "." && s[i + 1] === ".") continue;   // (the last of "..." decides)
    if (!endsAt(s, i)) continue;
    let end = i + 1;
    while (end < s.length && CLOSERS.includes(s[end])) end++;
    out.push({ start, end });
    start = end;
    while (start < s.length && SPACE.test(s[start])) start++;
    i = end - 1;
  }
  if (s.slice(start).trim()) out.push({ start, end: s.length });
  return out.map((x) => { let a = x.start; while (a < x.end && SPACE.test(s[a])) a++; return { start: a, end: x.end }; }).filter((x) => x.end > x.start);
}

// Whether the word starting at s[i] starts a sentence: the text's start, or after a sentence's end
// (by what's before it alone: capitals as you type can't wait for the next word). "maybe" ends
// (et al., U.S., …) count as no.
export function startsSentence(s, i) {
  let j = i - 1;
  while (j >= 0 && OPENERS.includes(s[j])) j--;
  if (j < 0) return true;
  if (!SPACE.test(s[j])) return false;
  while (j >= 0 && SPACE.test(s[j])) j--;
  if (j < 0) return true;
  while (j >= 0 && CLOSERS.includes(s[j])) j--;
  if (j < 0) return false;
  return ".!?‽".includes(s[j]) && stopKind(s, j) === "yes";
}

// A sentence's words (as Harper counts them: anything with a letter or digit between spaces)
export const wordCount = (text) => text.split(/[\s   ]+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;

// The sentences longer than `max` words (Harper's Long Sentences rule: more than 40), as issues
export function longSentences(text, max = 40) {
  return sentences(text).map((x) => ({ ...x, words: wordCount(text.slice(x.start, x.end)) })).filter((x) => x.words > max)
    .map((x) => ({ source: "Harper", rule: "LongSentences", kind: "Readability", category: "style", message: `This sentence is ${x.words} words long.`,
      problem: text.slice(x.start, x.end), start: x.start, end: x.end, suggestions: [] }));
}

// Harper's sentence ends misread a full stop after a bracket, a symbol or capitals ("(Fig. 1A).",
// "37 °C.", "U.S.", "et al."): its long-sentence check is made again with prose's (sentences.js, the
// same 40 words), and the checks for a capital at a sentence's start (Harper's and LanguageTool's)
// kept only where prose's says a sentence starts
export const SENTENCE_START_RULES = new Set(["SentenceCapitalization", "UPPERCASE_SENTENCE_START"]);
export function bySentences(issues, text, long = true) {
  const kept = issues.filter((i) => i.rule !== "LongSentences" && (!SENTENCE_START_RULES.has(i.rule) || startsSentence(text, i.start)));
  return long ? [...kept, ...longSentences(text)] : kept;
}
