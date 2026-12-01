// Insert ▸ Symbol: a click on a symbol puts it in and closes the box (symbolbox.js); a click
// elsewhere in the box (the search field, a group's name) does neither.
import { test } from "node:test";
import assert from "node:assert/strict";
import { symbolPicks } from "../src/symbolbox.js";

test("a symbol clicked: put in, and the box closes", () => {
  const listeners = [];
  const body = { addEventListener: (type, f) => { assert.equal(type, "click"); listeners.push(f); } };
  const picked = [], closed = [];
  let focused = 0;
  const onOpen = symbolPicks(body, (c) => picked.push(c), () => focused++);
  onOpen({}, (v) => closed.push(v));
  assert.equal(focused, 1, "the search field focused when it opens");
  const click = (target) => listeners.forEach((f) => f({ target }));
  click({ closest: () => null });   // (the search field)
  assert.deepEqual([picked, closed], [[], []], "not a symbol: nothing");
  click({ closest: (sel) => (sel === ".sym" ? { dataset: { c: "α" } } : null) });
  assert.deepEqual(picked, ["α"]);
  assert.deepEqual(closed, ["α"], "closed straight after");
});
