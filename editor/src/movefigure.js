// A figure or a table moved up or down the page after it's placed (Picture ▸ Move Up / Move Down,
// ⌥↑ / ⌥↓ while it's selected): past the paragraph, heading, figure or table before or after it.
// Its legend is part of it and goes with it; the figures renumber in their new order and every
// reference follows. It stays within the main text or within the supplement, and below the title
// and the abstract.

import { NodeSelection } from "prosemirror-state";
import { schema } from "./schema.js";

const N = schema.nodes;
const MOVABLE = () => [N.figure, N.table_figure, N.math_display];
const FIXED = () => [N.title, N.abstract, N.supplement, N.supplement_link];

// The figure, table or numbered equation the selection is (or is in: the cursor in its legend or
// a cell), as {node, pos, parent, index, start (the parent's content start)}; null if none
export function movableAt(state) {
  const sel = state.selection;
  let pos = null;
  if (sel instanceof NodeSelection && MOVABLE().includes(sel.node.type)) pos = sel.from;
  else {
    for (let d = sel.$from.depth; d > 0; d -= 1) {
      if (MOVABLE().includes(sel.$from.node(d).type)) { pos = sel.$from.before(d); break; }
    }
  }
  if (pos === null) return null;
  const $pos = state.doc.resolve(pos);
  return { node: state.doc.nodeAt(pos), pos, parent: $pos.parent, index: $pos.index(), start: $pos.start() };
}

// Where it would go: the position before the block above it (dir -1) or after the block below it
// (dir 1) in its own part of the document, or null when there's nowhere (the first thing under
// the title and abstract; the last before the supplement)
export function moveTarget(state, dir) {
  const at = movableAt(state);
  if (!at) return null;
  const other = dir < 0 ? (at.index > 0 ? at.parent.child(at.index - 1) : null)
    : (at.index < at.parent.childCount - 1 ? at.parent.child(at.index + 1) : null);
  if (!other || FIXED().includes(other.type)) return null;
  return { at, other, to: dir < 0 ? at.pos - other.nodeSize : at.pos + other.nodeSize };
}

export const canMove = (state, dir) => !!moveTarget(state, dir);

// The command: one undo step, the moved item selected where it lands
export function moveItem(dir) {
  return (state, dispatch) => {
    const target = moveTarget(state, dir);
    if (!target) return false;
    if (!dispatch) return true;
    const { at, to } = target;
    const tr = state.tr.delete(at.pos, at.pos + at.node.nodeSize).insert(to, at.node);
    tr.setSelection(NodeSelection.create(tr.doc, to));
    dispatch(tr.scrollIntoView());
    return true;
  };
}
