// The authors typed under the title, where the journal prints Document Info's instead: the pages
// and exports leave those lines out, so the authors don't print twice (pandoc.js typedAuthorsOut).
// In the editor they're greyed, as a part the journal doesn't use is (structure.js), with a note
// under them saying so. They stay in the document, and print for a journal that prints the typed
// lines (bioRxiv's way), or when Document Info has no authors.
import { Plugin, PluginKey } from "prosemirror-state";
import { Decoration, DecorationSet } from "prosemirror-view";
import { schema } from "./schema.js";
import { typedAuthors } from "./switching.js";

export const typedAuthorsKey = new PluginKey("typedAuthors");

// The note under the greyed lines
export const typedAuthorsNote = (name) => `Not printed: ${name} prints the authors from Document Info (Layout ▸ Document Info)`;

// leftOut() is the journal's name while the typed lines are left out (app.js typedAuthorsOut), else null
export function typedAuthorsPlugin(leftOut) {
  return new Plugin({
    key: typedAuthorsKey,
    props: {
      decorations(state) {
        const name = leftOut();
        const doc = state.doc;
        if (!name || !doc.firstChild || doc.firstChild.type !== schema.nodes.title) return null;
        const typed = typedAuthors(doc);
        if (!typed) return null;
        const lines = [];
        doc.forEach((n, pos) => { if (pos >= typed.from && pos < typed.to) lines.push([pos, n]); });
        const decos = lines.map(([pos, n], i) => Decoration.node(pos, pos + n.nodeSize, i === lines.length - 1
          ? { class: "prose-unused prose-unused-head", "data-note": typedAuthorsNote(name) }
          : { class: "prose-unused" }));
        return DecorationSet.create(doc, decos);
      },
    },
  });
}
