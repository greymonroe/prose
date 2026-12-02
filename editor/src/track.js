// Track Changes: the suggest-changes library records insertions and deletions; this adds who made
// each one and when, and finds, accepts and rejects them.

import { Plugin } from "prosemirror-state";
import { TextSelection } from "prosemirror-state";
import { closeHistory } from "prosemirror-history";
import {
  applySuggestion, applySuggestions, revertSuggestion, revertSuggestions, suggestChangesKey,
} from "@handlewithcare/prosemirror-suggest-changes";

const KINDS = ["insertion", "deletion"];

// 1. Who and when: suggestion marks added without an author get the current user and time
export function authorPlugin(getAuthor) {
  return new Plugin({
    appendTransaction(trs, oldState, state) {
      if (!trs.some((t) => t.docChanged || t.steps.length)) return null;
      // The parts of the document these transactions touched
      let ranges = [];
      for (const tr of trs) {
        ranges = ranges.map(([f, t]) => [tr.mapping.map(f, -1), tr.mapping.map(t, 1)]);
        tr.steps.forEach((step, i) => {
          const after = tr.mapping.slice(i + 1);
          step.getMap().forEach((oS, oE, nS, nE) => ranges.push([after.map(nS, -1), after.map(nE, 1)]));
          if (step.from !== undefined && step.to !== undefined) ranges.push([after.map(step.from, -1), after.map(step.to, 1)]);
          if (step.pos !== undefined) ranges.push([after.map(step.pos, -1), after.map(step.pos + 1, 1)]);
        });
      }
      const size = state.doc.content.size;
      const author = getAuthor() || "Unknown author";
      const date = new Date().toISOString();
      let tr = null;
      for (const [f, t] of ranges) {
        const from = Math.max(0, Math.min(f, t)), to = Math.min(size, Math.max(f, t));
        if (to <= from) continue;
        state.doc.nodesBetween(from, to, (node, pos) => {
          for (const mark of node.marks) {
            if (!KINDS.includes(mark.type.name) || mark.attrs.author) continue;
            const fixed = mark.type.create({ ...mark.attrs, author, date });
            tr = tr || state.tr;
            if (node.isInline) {
              tr.removeMark(pos, pos + node.nodeSize, mark).addMark(pos, pos + node.nodeSize, fixed);
            } else {
              tr.removeNodeMark(pos, mark).addNodeMark(pos, fixed);
            }
          }
          return true;
        });
      }
      return tr;
    },
  });
}

// 2. Finding suggestions
export function listSuggestions(doc) {
  const byId = new Map();
  doc.descendants((node, pos) => {
    for (const mark of node.marks) {
      if (!KINDS.includes(mark.type.name)) continue;
      const id = mark.attrs.id;
      const s = byId.get(id) || { id, kind: mark.type.name, author: mark.attrs.author, date: mark.attrs.date, from: pos, to: pos, text: "" };
      s.from = Math.min(s.from, pos);
      s.to = Math.max(s.to, pos + node.nodeSize);
      if (node.isText) s.text += node.text;
      byId.set(id, s);
    }
    return true;
  });
  return [...byId.values()].sort((a, b) => a.from - b.from);
}

export function suggestionAt(state) {
  const { from, to } = state.selection;
  const all = listSuggestions(state.doc);
  return all.find((s) => from <= s.to && to >= s.from) || null;
}

export function goToSuggestion(dir) {
  return (state, dispatch) => {
    const all = listSuggestions(state.doc);
    if (!all.length) return false;
    const { from, to } = state.selection;
    const next = dir > 0 ? all.find((s) => s.from > to - (from === to ? 0 : 1) && s.from !== from) || all[0]
      : [...all].reverse().find((s) => s.to < from) || all[all.length - 1];
    if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, next.from, next.to)).scrollIntoView());
    return true;
  };
}

// 3. Accepting and rejecting.
// The library (0.1.8) removes only the first two pieces of a deletion (or, rejecting, an insertion)
// made of three or more pieces of differently formatted text: "are *very* variable" deleted and
// accepted left " variable". So each such run is removed whole here first, and the library does
// the rest (the shorter ones, the marks on what stays, whole paragraphs, formatting changes).
function longRuns(doc, type, id) {
  const runs = [];
  doc.descendants((node, pos) => {
    if (!node.inlineContent) return true;
    let start = null, count = 0, end = 0;
    const close = () => { if (count >= 3) runs.push([start, end]); start = null; count = 0; };
    node.forEach((child, offset) => {
      const m = type.isInSet(child.marks);
      if (m && (id === undefined || m.attrs.id === id)) {
        if (start === null) start = pos + 1 + offset;
        count++;
        end = pos + 1 + offset + child.nodeSize;
      } else close();
    });
    close();
    return false;
  });
  return runs;
}

function whole(command, kind) {
  return (id) => (state, dispatch) => {
    const run = id === undefined ? command : command(id);
    const runs = longRuns(state.doc, state.schema.marks[kind], id);
    if (!runs.length) return run(state, dispatch);
    if (!dispatch) return true;
    const tr = state.tr.setMeta(suggestChangesKey, { skip: true });
    for (const [from, to] of runs.reverse()) {
      // (as the library does: a space either side, one of them goes too)
      const spaced = tr.doc.textBetween(from - 1, from, "x", "x") === " " && to < tr.doc.content.size && tr.doc.textBetween(to, to + 1, "x", "x") === " ";
      tr.delete(from, to + (spaced ? 1 : 0));
    }
    run(state.apply(tr), (t) => { for (const step of t.steps) tr.step(step); });
    dispatch(tr);
    return true;
  };
}

export const acceptOne = whole(applySuggestion, "deletion");
export const rejectOne = whole(revertSuggestion, "insertion");
export const acceptAll = whole(applySuggestions, "deletion")();
export const rejectAll = whole(revertSuggestions, "insertion")();

export function acceptAt(state, dispatch) {
  const s = suggestionAt(state);
  return s ? acceptOne(s.id)(state, dispatch) : false;
}

export function rejectAt(state, dispatch) {
  const s = suggestionAt(state);
  return s ? rejectOne(s.id)(state, dispatch) : false;
}

// 4. By reviewer: who made changes (and how many), and all of one person's accepted or rejected in
// one change (one Undo), not itself recorded as a change
export function reviewers(doc) {
  const out = new Map();
  for (const s of listSuggestions(doc)) {
    const name = s.author || "Unknown author";
    const r = out.get(name) || { name, insertions: 0, deletions: 0 };
    if (s.kind === "insertion") r.insertions++; else r.deletions++;
    out.set(name, r);
  }
  return [...out.values()];
}

function byReviewer(name, command) {
  return (state, dispatch) => {
    const ids = [...new Set(listSuggestions(state.doc).filter((s) => (s.author || "Unknown author") === name).map((s) => s.id))];
    return byIds(ids, command)(state, dispatch);
  };
}

// These changes (Claude's last version: claudepane.js) accepted or rejected in one Undo
export const acceptIds = (ids) => byIds(ids, acceptOne);
export const rejectIds = (ids) => byIds(ids, rejectOne);

function byIds(wanted, command) {
  return (state, dispatch) => {
    const here = new Set(listSuggestions(state.doc).map((s) => s.id));
    const ids = wanted.filter((id) => here.has(id));
    if (!ids.length) return false;
    if (!dispatch) return true;
    const tr = state.tr;
    let st = state;
    for (const id of ids) {
      command(id)(st, (t) => { for (const step of t.steps) tr.step(step); st = st.apply(t); });
    }
    dispatch(closeHistory(tr).setMeta(suggestChangesKey, { skip: true }));   // (its own Undo)
    return true;
  };
}

export const acceptAllBy = (name) => byReviewer(name, acceptOne);
export const rejectAllBy = (name) => byReviewer(name, rejectOne);
