// A blank prose: "Start typing, or drop a Word file here", with Open a Document… (a prose document or a
// Word file: File ▸ Open takes both), in the empty page until something is typed (or the document is
// one opened).
import { Plugin } from "prosemirror-state";
import { Decoration, DecorationSet } from "prosemirror-view";

// Blank: an empty title and one empty paragraph
export function isBlankDoc(doc) {
  return doc.childCount === 2 && doc.child(0).type.name === "title" && !doc.child(0).content.size
    && doc.child(1).type.name === "paragraph" && !doc.child(1).content.size;
}

export function blankHintPlugin(show, actions) {
  return new Plugin({
    props: {
      decorations(state) {
        if (!show() || !isBlankDoc(state.doc)) return null;
        const pos = state.doc.child(0).nodeSize + 1;   // (in the empty paragraph)
        return DecorationSet.create(state.doc, [Decoration.widget(pos, () => {
          const el = document.createElement("div");
          el.className = "blank-hint";
          el.contentEditable = "false";
          el.innerHTML = '<p class="bh-text">Start typing, or drop a Word file here.</p>'
            + '<p class="bh-buttons"><button data-a="open">Open a Document…</button></p>';
          el.addEventListener("mousedown", (e) => {
            const b = e.target.closest("button");
            if (!b) return;
            e.preventDefault();
            actions[b.dataset.a]();
          });
          return el;
        }, { side: 1, key: "blank-hint", ignoreSelection: true, stopEvent: () => true })]);
      },
    },
  });
}
