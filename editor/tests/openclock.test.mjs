// How long a document took to open (openclock.js): one line for prose's log, its steps in order,
// the pages counted from when the document could be typed in, and the window's stalls.
import { test } from "node:test";
import assert from "node:assert/strict";
import { OpenClock } from "../src/openclock.js";

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
// (a window in front, drawing frames)
globalThis.document = { hidden: false, hasFocus: () => true };
globalThis.requestAnimationFrame = (f) => setTimeout(f, 16);

async function lineOf(clock, ms = 2000) {
  const until = Date.now() + ms;
  while (Date.now() < until) {
    if (clock.run && clock.run.line) return clock.run.line;
    await wait(10);
  }
  return null;
}

test("a document prose started with: timed from the launch, step by step, then its pages", async () => {
  const said = [];
  const clock = new OpenClock((l) => said.push(l), { watchMs: 80 });
  const now = Date.now();
  clock.begin("sunflower_draft_v5", { process: now - 3000, window: now - 1500 }, now - 1000);
  clock.mark("read");
  clock.mark("convert");
  clock.mark("editor");
  clock.shown();
  await wait(40);
  clock.pages(true);
  const line = await lineOf(clock);
  assert.match(line, /^opened “sunflower_draft_v5” in 3\.\d s \(from launch\): start 1\.5, page 0\.5, setup 1\.0, read 0\.0, convert 0\.0, editor 0\.0, shown 0\.\d; pages 0\.\d s after; no stalls$/);
  assert.deepEqual(said, [line]);   // (said once)
  clock.pages(true);
  assert.equal(said.length, 1);
});

test("File ▸ Open: timed from when it was asked for, with no launch steps", async () => {
  const clock = new OpenClock(() => {}, { watchMs: 40 });
  clock.begin("letter");
  clock.mark("read");
  clock.shown();
  clock.pages(true);
  const line = await lineOf(clock);
  assert.match(line, /^opened “letter” in 0\.\d s: read 0\.0, shown 0\.\d; pages 0\.0 s after; no stalls$/);
});

test("pages ready before the document is drawn are said as at once; pages that failed are said so", async () => {
  const a = new OpenClock(() => {}, { watchMs: 40 });
  a.begin("a");
  a.pages(true);   // (before shown: kept)
  a.shown();
  assert.match(await lineOf(a), /; pages 0\.0 s after; no stalls$/);
  const b = new OpenClock(() => {}, { watchMs: 40 });
  b.begin("b");
  b.shown();
  await wait(20);
  b.pages(false);
  assert.match(await lineOf(b), /; pages failed after 0\.\d s; no stalls$/);
});

test("the window not answering while it's in front is counted; behind other windows it isn't", async () => {
  const clock = new OpenClock(() => {}, { watchMs: 400 });
  clock.begin("busy");
  clock.shown();
  await wait(300);   // (shown, and the watch under way)
  const t = Date.now();
  while (Date.now() - t < 250) { /* the editor busy for a quarter of a second */ }
  clock.pages(true);
  assert.match(await lineOf(clock), /; 1 stall, longest 0\.[23] s, the last over at 0\.\d s$/);
  // (behind: macOS slows its timers, which isn't the editor being busy)
  globalThis.document = { hidden: false, hasFocus: () => false };
  try {
    const behind = new OpenClock(() => {}, { watchMs: 400 });
    behind.begin("behind");
    behind.shown();
    await wait(300);
    const t2 = Date.now();
    while (Date.now() - t2 < 250) { /* busy */ }
    behind.pages(true);
    assert.match(await lineOf(behind), /; no stalls$/);
  } finally {
    globalThis.document = { hidden: false, hasFocus: () => true };
  }
});

test("a document opened before the last one's line was written: only the newer is said", async () => {
  const said = [];
  const clock = new OpenClock((l) => said.push(l), { watchMs: 40 });
  clock.begin("first");
  clock.shown();
  clock.begin("second");
  clock.shown();
  clock.pages(true);
  await lineOf(clock);
  await wait(100);
  assert.equal(said.length, 1);
  assert.match(said[0], /^opened “second” /);
});

test("loads after the document was shown (a version put back, a comparison) aren't put down to its opening", async () => {
  const clock = new OpenClock(() => {}, { watchMs: 40 });
  clock.begin("doc");
  clock.mark("read");
  clock.shown();
  await wait(300);
  clock.mark("convert");
  clock.mark("editor");
  clock.pages(true);
  assert.match(await lineOf(clock), /^opened “doc” in 0\.\d s: read 0\.0, shown 0\.\d; pages/);
});
