// Sentence ends (sentences.js): a full stop after a bracket, a symbol, a unit or capitals ends a
// sentence ("(Fig. 1A).", "SFL-1.", "37 °C."); "Fig.", "e.g.", initials and numbers don't; "et al.",
// "etc." and "U.S." only before a capital. The long-sentence check and the capital-at-a-start checks
// (grammar.js bySentences) go by it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { sentences, startsSentence, endsAt, longSentences, wordCount, bySentences } from "../src/sentences.js";

const words = (n, w = "tree") => Array.from({ length: n }, () => w).join(" ");
const split = (s) => sentences(s).map((x) => s.slice(x.start, x.end));

test("a full stop after a bracket, a symbol, a unit or capitals ends the sentence", () => {
  assert.deepEqual(split("Trees grew (Fig. 1A). They died."), ["Trees grew (Fig. 1A).", "They died."]);
  assert.deepEqual(split("It was grown in SFL-1. It died."), ["It was grown in SFL-1.", "It died."]);
  assert.deepEqual(split("Kept at 37 °C. Then moved."), ["Kept at 37 °C.", "Then moved."]);
  assert.deepEqual(split("Kept at 25°C. Then moved."), ["Kept at 25°C.", "Then moved."]);
  assert.deepEqual(split("Seen in DNA. Then RNA."), ["Seen in DNA.", "Then RNA."]);
  assert.deepEqual(split("Up 10%. Then down [1]. And so (P < 0.05)! Why?"), ["Up 10%.", "Then down [1].", "And so (P < 0.05)!", "Why?"]);
  assert.deepEqual(split("He said “so.” Then left."), ["He said “so.”", "Then left."]);
});

test("abbreviations, initials and numbers don't end one", () => {
  assert.deepEqual(split("As in Fig. 2 and Figs. 3–4, e.g. here, i.e. there, cf. Table 1, approx. five."), ["As in Fig. 2 and Figs. 3–4, e.g. here, i.e. there, cf. Table 1, approx. five."]);
  assert.deepEqual(split("J. Smith grew A. thaliana at 0.05 mM. Done."), ["J. Smith grew A. thaliana at 0.05 mM.", "Done."]);
  assert.deepEqual(split("Helianthus sp. and spp. in the field."), ["Helianthus sp. and spp. in the field."]);
});

test("“et al.”, “etc.” and “U.S.” end one only before a capital", () => {
  assert.deepEqual(split("Smith et al. showed it. Done."), ["Smith et al. showed it.", "Done."]);
  assert.deepEqual(split("As Smith et al. (2020) showed."), ["As Smith et al. (2020) showed."]);
  assert.deepEqual(split("As shown by Smith et al. The trees grew."), ["As shown by Smith et al.", "The trees grew."]);
  assert.deepEqual(split("Grown in the U.S. and Canada."), ["Grown in the U.S. and Canada."]);
  assert.deepEqual(split("Grown in the U.S. Then moved."), ["Grown in the U.S.", "Then moved."]);
  assert.deepEqual(split("Apples, pears, etc. were grown. Done."), ["Apples, pears, etc. were grown.", "Done."]);
  assert.equal(endsAt("Smith et al. showed", 11), false);
});

test("where a sentence starts: the text's start, or after a real end", () => {
  const s = "The trees (Fig. 1A) grew. then (see above) they died. Smith et al. showed (“it”) so.";
  const at = (w) => startsSentence(s, s.indexOf(w));
  assert.equal(at("The"), true);
  assert.equal(at("then"), true);
  assert.equal(at("grew"), false);    // (after a closing bracket)
  assert.equal(at("they"), false);
  assert.equal(at("showed"), false);  // (after "et al.")
  assert.equal(at("it"), false);      // (after an opening bracket and quote)
  assert.equal(startsSentence("Grown in SFL-1. then", 16), true);
  assert.equal(startsSentence("Kept at 37 °C. then", 15), true);
  assert.equal(startsSentence("Grown in the U.S. then", 18), false);
  assert.equal(startsSentence("See Fig. then", 9), false);
  assert.equal(startsSentence("e.g. then", 5), false);
  assert.equal(startsSentence("  (the", 3), true);
});

test("long sentences: more than 40 words, split where sentences really end", () => {
  assert.equal(wordCount("SFL-1 at 37 °C (Fig. 1A)."), 6);
  // (two 25-word sentences joined at each kind of end Harper misread: never one 50-word sentence)
  for (const end of ["grew (Fig. 1A).", "grown in SFL-1.", "kept at 37 °C.", "found in the U.S.", "shown by Smith et al.", "grown at 25°C."]) {
    const s = `The ${words(22)} ${end} The ${words(23)} end.`;
    assert.deepEqual(longSentences(s), [], end);
  }
  // (and a long one with "Fig." and "et al." inside it is one sentence)
  const long = `The ${words(20)} (Fig. 2) as Smith et al. showed and ${words(20)} end.`;
  const got = longSentences(long);
  assert.equal(got.length, 1);
  assert.equal(got[0].start, 0);
  assert.equal(got[0].end, long.length);
  assert.match(got[0].message, /^This sentence is 50 words long\.$/);
  assert.equal(got[0].rule, "LongSentences");
});

test("Harper's long-sentence and sentence-start issues are made again by prose's sentence ends", () => {
  const text = `The ${words(22)} kept at 37 °C. The ${words(23)} end. Smith et al. showed it.`;
  const harper = [
    { source: "Harper", rule: "LongSentences", start: 0, end: 120, message: "This sentence is 52 words long." },
    { source: "Harper", rule: "SentenceCapitalization", start: text.indexOf("showed"), end: text.indexOf("showed") + 6 },
    { source: "Harper", rule: "RepeatedWords", start: 4, end: 13 },
  ];
  assert.deepEqual(bySentences(harper, text).map((i) => i.rule), ["RepeatedWords"]);
  const lower = "It grew (Fig. 1A). then it died.";
  const cap = [{ source: "Harper", rule: "SentenceCapitalization", start: lower.indexOf("then"), end: lower.indexOf("then") + 4 }];
  assert.equal(bySentences(cap, lower).length, 1);
  // (the long-sentence rule turned off in Rules…: none of prose's either)
  assert.equal(bySentences([], `The ${words(50)} end.`, false).length, 0);
  assert.equal(bySentences([], `The ${words(50)} end.`, true).length, 1);
});
