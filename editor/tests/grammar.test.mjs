// Grammar and style: a paragraph's text for the checkers (citations, cross-references and maths as
// stand-ins) and where each character is; Harper's issues placed in the document; the underlines kept
// in place as the text changes; issue kinds
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { EditorState } from "prosemirror-state";
import { LocalLinter, createBinaryModuleFromUrl, Dialect } from "harper.js";
import { schema } from "../src/schema.js";
import { blockText, textblocks, harperCategory, ltCategory, grammarPlugin, grammarKey, ignoreKey } from "../src/grammarcore.js";

const N = schema.nodes;
const t = (s) => schema.text(s);

test("a paragraph's text: citations, cross-references and maths read as stand-ins, each character's place kept", () => {
  const para = N.paragraph.create(null, [t("Trees die "), N.citation.create({ keys: ["a"] }), t(" as "), N.xref.create({ target: "fig-1" }), t(" shows.")]);
  const doc = N.doc.create(null, [N.title.create(null, t("T")), para]);
  const [b] = textblocks(doc).slice(1);
  const { text, starts, ends } = blockText(b.node, b.pos);
  assert.equal(text, "Trees die [1] as Fig. 1 shows.");
  const cite = text.indexOf("[1]");
  assert.equal(starts[cite], b.pos + "Trees die ".length, "the stand-in starts at its citation");
  assert.equal(ends[cite + 2], starts[cite] + 1, "and ends after it");
  const shows = text.indexOf("shows");
  assert.equal(doc.textBetween(starts[shows], ends[shows + 4]), "shows");
  const { stand } = blockText(b.node, b.pos);
  assert.deepEqual([stand[cite], stand[cite + 2], stand[cite - 1], stand[shows]], [true, true, false, false], "which characters are stand-ins");
});

test("Harper's issues, placed: 'a example' and 'the the' in a paragraph with a citation", async () => {
  // (Windows: the bytes as a data: URL, since harper.js reads a file: URL's pathname, "/D:/...", there)
  const wasm = new URL("../node_modules/harper.js/dist/harper_wasm_slim_bg.wasm", import.meta.url);
  const url = process.platform === "win32" ? `data:application/wasm;base64,${readFileSync(wasm).toString("base64")}` : wasm.href;
  const l = new LocalLinter({ binary: createBinaryModuleFromUrl(url, "slim"), dialect: Dialect.American });
  await l.setup();
  const para = N.paragraph.create(null, [t("Trees show a example "), N.citation.create({ keys: ["a"] }), t(" of the the problem.")]);
  const doc = N.doc.create(null, [N.title.create(null, t("T")), para]);
  const b = textblocks(doc)[1];
  const { text, starts, ends } = blockText(b.node, b.pos);
  const org = await l.organizedLints(text, { language: "plaintext" });
  const found = Object.entries(org).flatMap(([rule, lints]) => lints.map((x) => ({ rule, kind: x.lint_kind(), s: x.span().start, e: x.span().end })));
  const at = (rule) => found.find((f) => f.rule === rule);
  assert.ok(at("AnA") && at("RepeatedWords"), JSON.stringify(found));
  assert.equal(doc.textBetween(starts[at("AnA").s], ends[at("AnA").e - 1]), "a");
  assert.equal(doc.textBetween(starts[at("RepeatedWords").s], ends[at("RepeatedWords").e - 1]), "the the");
  assert.equal(harperCategory(at("RepeatedWords").kind), "style");
});

test("the underlines follow the text as it's edited before them; kinds; an ignored issue's key", () => {
  const doc = N.doc.create(null, [N.title.create(null, t("T")), N.paragraph.create(null, t("This is a example."))]);
  let s = EditorState.create({ schema, doc, plugins: [grammarPlugin()] });
  const from = 3 + "This is ".length + 1;
  s = s.apply(s.tr.setMeta(grammarKey, { issues: [{ id: 1, from, to: from + 1, category: "grammar" }] }));
  assert.equal(grammarKey.getState(s).decos.find().length, 1);
  s = s.apply(s.tr.insertText("Indeed, ", 4));
  const [deco] = grammarKey.getState(s).decos.find();
  assert.equal(s.doc.textBetween(deco.from, deco.to), "a", "moved with the text");
  assert.equal(grammarKey.getState(s).issues[0].from, deco.from);
  assert.equal(ltCategory("misspelling", "TYPOS", "MORFOLOGIK_RULE_EN_US"), "spelling");
  assert.equal(ltCategory("misspelling", "TYPOS", "CONFUSION_RULE_EFFECT_AFFECT"), "grammar", "a confused word (the n-gram data's) is grammar");
  assert.equal(ltCategory("misspelling", "MISC", "EN_A_VS_AN"), "grammar", "a/an is grammar, whatever LanguageTool calls it");
  assert.equal(ltCategory("style", "STYLE"), "style");
  assert.equal(ltCategory("grammar", "GRAMMAR"), "grammar");
  const issue = { source: "Harper", rule: "AnA", problem: "a" };
  assert.notEqual(ignoreKey(issue, "This is a example."), ignoreKey(issue, "That is a example."), "ignored in its own paragraph only");
});

test("spelling exchanges: whole words in any case, a document's own entry winning; not found again in their own replacement", async () => {
  const { exchangeList, exchangeMatches, exchangeRule } = await import("../src/grammarcore.js");
  const list = exchangeList([{ from: "SFL1", to: "SFL-1" }, { from: "AI", to: "AI (artificial intelligence)" }, { from: "SFL2", to: "H. annuus" }],
    [{ from: "sfl2", to: "Helianthus annuus" }]);
  assert.equal(list.find((e) => e.from.toLowerCase() === "sfl2").to, "Helianthus annuus", "the document's own wins");
  const text = "SFL1, sfl1 and SFL10 or SFL1a; SFL-1 already; AI (artificial intelligence) and AI.";
  const found = exchangeMatches(text, list).map((m) => text.slice(m.start, m.end));
  assert.deepEqual(found, ["SFL1", "sfl1", "AI"], "not SFL10, SFL1a, SFL-1, nor the AI inside its replacement");
  // As you type: the word just finished exchanged, the space kept
  const rule = exchangeRule(() => list);
  const doc = N.doc.create(null, [N.title.create(null, t("T")), N.paragraph.create(null, t("We used sfl1"))]);
  const state = EditorState.create({ schema, doc });
  const cursor = doc.content.size - 1;
  const before = state.doc.textBetween(state.doc.resolve(cursor).start(), cursor, null, "￼") + " ";
  const m = rule.match.exec(before);
  const tr = rule.handler(state, m, cursor - (m[0].length - 1), cursor);
  assert.equal(tr.doc.child(1).textContent, "We used SFL-1 ");
  const longer = EditorState.create({ schema, doc: N.doc.create(null, [N.title.create(null, t("T")), N.paragraph.create(null, t("We used SFL10"))]) });
  const m2 = rule.match.exec("We used SFL10 ");
  assert.equal(rule.handler(longer, m2, longer.doc.content.size - 1 - (m2[0].length - 1), longer.doc.content.size - 1), null, "SFL10 left alone");
});
