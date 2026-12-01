// Build the editor into prose/ui: its script (js/editor.js), the same with the self-test beside it
// (js/editor-selftest.js, which the local server gives in its place when prose runs its self-test:
// PROSE_SMOKE=1), and MathLive's fonts and styles. The editor's script is made smaller (spaces and
// spelled-out syntax taken out) with its names kept, so an error's trace in a problem report still
// reads; --minify takes the names too.
//
// The bundle's first line names the sources it was built from (a SHA-256 of editor/src's .js, .mjs,
// .json and .css files, each as its path, a NUL, its bytes with CRLF read as LF, a NUL, in path
// order): a pytest (tests/test_bundle_fresh.py) works the same out and fails when the bundle is
// older than them.
import { build } from "esbuild";
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";

// (fileURLToPath, not the URL's pathname: on Windows that is "/C:/...", which isn't a path there)
const ui = fileURLToPath(new URL("../prose/ui/", import.meta.url)).replaceAll("\\", "/");
const src = fileURLToPath(new URL("./src/", import.meta.url)).replaceAll("\\", "/");

// (and labapp's web parts the editor takes in, prose/_labapp/web: as _labapp/web/<file>)
const labappWeb = fileURLToPath(new URL("../prose/_labapp/web/", import.meta.url)).replaceAll("\\", "/");
function sourceHash(root = src, web = labappWeb) {
  const files = [];   // [name in the hash, path]
  const walk = (dir, rel, prefix) => {
    for (const e of readdirSync(dir, { withFileTypes: true })) {
      if (e.name.startsWith(".")) continue;
      const r = rel ? `${rel}/${e.name}` : e.name;
      if (e.isDirectory()) walk(`${dir}/${e.name}`, r, prefix);
      else if (/\.(m?js|json|css)$/.test(e.name)) files.push([prefix + r, `${dir}/${e.name}`]);
    }
  };
  walk(root.replace(/\/$/, ""), "", "");
  if (existsSync(web)) walk(web.replace(/\/$/, ""), "", "_labapp/web/");
  // (sorted by code point, as Python's sorted() does)
  files.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const h = createHash("sha256");
  for (const [f, path] of files) {
    h.update(Buffer.from(f, "utf8"));
    h.update(Buffer.from([0]));
    // (line ends as git checks them out on Windows, CRLF, read as LF: the same hash on every system)
    h.update(Buffer.from(readFileSync(path, "latin1").replaceAll("\r\n", "\n"), "latin1"));
    h.update(Buffer.from([0]));
  }
  return h.digest("hex");
}

const common = {
  bundle: true,
  format: "iife",
  target: ["safari15"],
  sourcemap: false,
  legalComments: "eof",
  external: ["fs"],   // (harper.js reads its binary with Node's fs only when run under Node)
  logLevel: "info",
};

await build({
  ...common,
  entryPoints: ["src/main.js"],
  outfile: `${ui}js/editor.js`,
  banner: { js: `/* prose editor, built from editor/src sha256=${sourceHash()} */` },
  minifyWhitespace: true,
  minifySyntax: true,
  minifyIdentifiers: process.argv.includes("--minify"),
});
await build({ ...common, entryPoints: ["src/selftest-entry.js"], outfile: `${ui}js/editor-selftest.js` });

// Harper (grammar as you write: grammar.js) runs from its WebAssembly, loaded from beside the editor
mkdirSync(`${ui}harper`, { recursive: true });
cpSync("node_modules/harper.js/dist/harper_wasm_slim_bg.wasm", `${ui}harper/harper_wasm_slim_bg.wasm`);
cpSync("node_modules/harper.js/LICENSE", `${ui}harper/LICENSE`, { force: true, errorOnExist: false });

// MathLive draws maths with its own fonts
mkdirSync(`${ui}mathlive`, { recursive: true });
cpSync("node_modules/mathlive/fonts", `${ui}mathlive/fonts`, { recursive: true });
cpSync("node_modules/mathlive/mathlive-fonts.css", `${ui}mathlive/mathlive-fonts.css`);
cpSync("node_modules/mathlive/mathlive-static.css", `${ui}mathlive/mathlive-static.css`);
