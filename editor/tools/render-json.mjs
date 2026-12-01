// For tests: pandoc JSON on stdin -> the editor's document -> render JSON (with page markers)
import { pandocToDoc, docToPandoc } from "../src/pandoc.js";

let input = "";
for await (const chunk of process.stdin) input += chunk;
const { doc, meta } = pandocToDoc(JSON.parse(input));
const out = docToPandoc(doc, meta, { markers: true });
process.stdout.write(JSON.stringify({ pandoc: out.pandoc, blocks: out.blocks.map((b) => ({ id: b.id, text: b.text })) }));
