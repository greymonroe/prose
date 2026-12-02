# How prose fits together

```
 editor (ProseMirror, editor/src)          Python (prose/)                      outputs
 ───────────────────────────────           ──────────────────────────           ─────────────
 the document as you type it   ──pandoc JSON──►  pandoc + filters/prose.lua ──►  Typst  → pages on screen, PDF
   (schema.js: one node or mark                   + templates/<journal>/    ──►  LaTeX  → journal package (zip)
    per pandoc element)                                                     ──►  Word   → .docx
                               ◄──page map──  render.py: Typst in-process
                                              (markers say where each block landed)
```

## 1. One document, three outputs

- **The editor's document (`editor/src/schema.js`) maps one to one onto pandoc's.** `pandoc.js` converts
  both ways, following pandoc's own Word conventions:
  - comments are `Span.comment-start/end`
  - tracked changes are `Span.insertion/deletion` with author and date
  - cross-references are citations with keys `fig-`, `tbl-` and `eq-`
- **One pandoc filter (`prose/filters/prose.lua`) does what differs per output:**
  - numbering and references
  - figures at true size, with their crop
  - tracked changes accepted for Typst and LaTeX, kept for Word
  - page breaks and landscape pages
- **Figures carry their crop** as millimetres off each edge (`crop-top`, `crop-bottom`, `crop-left`,
  `crop-right`), plus `autocrop` when the crop follows the drawing. That crop is top and bottom
  only, measured to the ink by `workspace.content_rows` (150 dpi, then 2400 dpi at each edge).
  Without `autocrop`, a crop is one made by hand. Each output applies it its own way:
  - Typst clips the figure (`truesize` in `screen.typ`).
  - LaTeX trims PDFs (`trim=…,clip`). PNG and JPEG figures go into the package already cropped,
    because LaTeX trims a picture in its own units and assumes 72 dpi when the file doesn't say.
  - Word gets a PNG of what shows (`workspace.png_copy`).
- **Journals** (`prose/journals.py`) are the 16 journals mosaic knows, plus General. Each is one
  **journal file** in the shared library (`prose/_labapp/builtin_journals/<key>.json`, vendored from
  labapp; the format: `docs/journal-format.md`), which both apps read: mosaic its figure sizes and
  rules, prose everything; `journals.py` makes its tables from them as prose starts. Each journal has:
  - its settings for the one Typst template, `templates/screen.typ` (paper, figure label, caption
    style, fonts), which the editor's page sheets copy
  - `templates/<key>/`: `journal.latex` plus the publisher's class and bibliography style, listed
    with their checksums in its journal file's `latex`, with where each came from in `SOURCE.md`. Check one with
    `tools/check_latex_template.py <key>`.
  - `templates/csl/<key>.csl`, its citation style (`tools/fetch_csl.py`, from the journal file's
    `references.csl`)
  - the Word reference document for its paper size (`templates/word/`)
- **In-house templates** (a lab's own, such as `templates/biorxiv_monroe/`) are journal files of
  kind `"house"` (`thesis`, `letter`), with their own files in `templates/<key>/`. Each sets:
  - page, margins and styles, and its CSL by name
  - a `look` the Typst template, the filter and the editor follow: heading colour, title
    alignment, caption font and size, bold references to figures, running head and logo,
    page-number position, authors typed in the text, figures repeated under "Figures"
  - a starter document for File ▸ New
  - a Word reference document (the template's own styles, page and headers, whose running-head
    placeholder is replaced on export)

## 2. Pages and page breaks

- **Each render** (`render.py`):
  1. The editor sends its document with an invisible Typst marker before every block.
  2. pandoc writes Typst.
  3. Typst compiles it in the app's process. It keeps its caches, so after an edit a paper
     recompiles in about 0.05 s and a 150-page thesis in about 0.2 s.
  4. The markers report each block's page and height.
- **Where each page starts.** A page whose first block starts at its top margin starts with that
  block. Otherwise the page starts inside the last block that began earlier: its first words, read
  from the PDF, are found in that block's text.
- **In the editor**, those positions become decorations (`pages.js`): dotted lines in Draft, sheet
  gaps padded to a full page in Print Layout. They move with the text until the next render.

## 3. Files

- **Extensions (16 Nov 2026, Matthew's choice):** documents are `.pwf` ("prose writing file");
  `.prose` ones from before open everywhere a document opens and Save keeps them under their own
  names until Save As. `constants.py` has `DOC_EXT` and `LEGACY_DOC_EXTS` (and
  mosaic's `.mff`, `.mosaic`, `.figasm` for figures from mosaic); the editor gets them through
  `app_info` (`docExts`, `mosaicExts`). The Mac app declares a type for each (one kind, one
  document icon). A journal's copy of a mosaic figure is named like its document
  (`_cell.mff`, or `_cell.mosaic` beside a `.mosaic`). The settings folder and conda env keep their names.
- **A `.pwf` file** (or an older `.prose`) is a zip (`docfile.py`):
  - `document.md` (readable) and `document.json` (exact, what prose opens unless the Markdown was
    edited since)
  - `review.json` (comment threads)
  - `references.json` (CSL JSON)
  - `settings.json`
  - `assets/` (figures named by sha256)
- **While a document is open**, its figures, Typst source and page pictures live in a working
  folder in `~/Library/Caches/prose/work/`.
- **Recovery copies** (`recovery.py`): about every 30 seconds while there are unsaved changes, the
  editor sends what a save would write. It goes to `~/Library/Application Support/prose/recovery/<working
  folder id>/`, with figures hard-linked from the working folder. Each folder is locked with
  `flock` by the prose that has the document open. A folder whose lock is free was left by a crash,
  and prose offers it back at start-up. Saving, closing without saving, or quitting removes it.
- **Versions** (`versions.py`): every save is also kept in `~/Library/Application
  Support/prose/versions/<document id>/` as gzipped JSON, with each figure stored once by its
  sha256 name. The document id is in `settings.json`, so renames and moves keep the history; Save
  As makes a new id. The thinning keeps every save from the last hour, then the newest of each
  hour for a day, of each day for a month, and of each week after that.
  While History is on, saves aren't kept here (the folder is left as it is).
- **History** (`history.py`, on the shared `_labapp/historyservice.py`, `history.py` and
  `historyimport.py`; the panel and its settings `_labapp/web/history.js`): off until switched on
  (prefs `history`). One git repository (dulwich) for all documents in `~/Library/Application
  Support/prose/history/`, each document's record in `documents/<id>.json`. A checkpoint is the
  document unpacked: `document.json`, `review.json`, `references.json`, `settings.json` and
  `assets/<sha256 name>`, each figure stored once across checkpoints and documents. Before a save
  writes the file, `prepare_save` gives the id it carries (a Finder duplicate's first save: a new
  one by the `duplicates` setting, or `{"ask": "duplicate"}` back to the editor); after, `saved`
  makes the checkpoint. Save As starts the new id's history at the original's newest (`fork`). The
  recovery copy's call asks `editing_due` and makes an editing checkpoint when it's due (not for a
  Finder duplicate not saved yet, so nothing of it lands in the original's history). The editor's
  named copies (`keep_version`: Sent as Word, Sent to Google Docs) are named checkpoints while it's
  on; `version_pandoc` finds an id in History or in `versions/`, whichever has it, since the import
  (`historyimport.import_prose`, on first switching on) keeps the versions' ids. `history_offer`
  offers History once to someone with versions and no History setting (prefs `historyOffered`).
- **Word import tidying** (`wordimport.py`): comment replies, which Word ties to their first
  comment in `commentsExtended.xml` and pandoc reads as separate comments, go back into threads.
  Each reply's own start marker would otherwise run to the end of the document. Empty headings
  are dropped.
- **Paperpile's citations from Google Docs** (`paperpile.py`): text linked to
  `paperpile.com/c/<document>/<paper>+<paper>`, with one code per paper in the order the text
  names them. A code belongs to the Google document the citation was made in, so a paper can have
  several codes. Each paper is matched in the library (Paperpile's BibTeX link and .bib files) by
  its first authors and year, or by title. A link becomes a pandoc `Cite` only when all its papers
  are found and the text is only names and years. Papers that match several entries are left
  for the user to choose, and old reference-list entries (`paperpile.com/b/...`) for papers now
  cited go.
- **The title bar's name** (`app/mactitle.py`, adapted from mosaic): a local AppKit event monitor
  takes double-clicks (Rename) and right-clicks (its menu) on the title's text only. A double-click
  elsewhere on the title bar is AppKit's own (zoom, fill or minimise, as System Settings says), with
  glass too: the glass goes in the window's content view, never its frame view, which would cost
  the title bar its double-click (`_labapp/mac/glass.py`).

## 4. The app

- **`prose/app/`** is the Mac shell, adapted from mosaic:
  - a pywebview window
  - a local server on 127.0.0.1 with a random token (`server.py`)
  - the methods the editor calls (`api.py`)
  - the menu bar (`macmenu.py`, built from the editor's own menu description)
- **The editor (`editor/src/app.js`)** owns the ribbon, panes, status bar, dialogs and commands.
  `selftest.js` checks them inside the real window.

- **Claude** (`app/claude.py`, `editor/src/claude.js`, `claudepane.js`): the person's own Claude
  Code (`claude -p --output-format stream-json --tools "" --strict-mcp-config`), run in a folder of
  prose's cache so `--resume` finds a follow-up's conversation. The passage goes as text with
  `<i> <b> <sup> <sub> <sc> <u>` for formatting and `⟦n⟧` for each citation, cross-reference,
  equation or line break; the reply's `<passage>` of `<p>`s is checked (every placeholder once, no
  citation typed as text, the same number of paragraphs) and compared word by word with the
  original, so kept words keep their marks (comments, links) and the rest is Claude's insertions
  and deletions. A plugin follows the paragraphs' positions; a follow-up replaces Claude's last
  version only while the document still has it. `fake_claude.py` stands in for Claude Code in the
  tests and the self-test (`PROSE_CLAUDE`). A comment card's Ask Claude (`answerComment`) sends the
  thread too, in "comment" mode: the reply's `<reply>` goes in the thread (`comments.postAs`,
  `byClaude`), and a `<passage>` only when the text should change.

## 5. Next

- **Sharing with co-authors who use prose:**
  - a CRDT (Yjs) document with per-author change files in a shared folder
  - then Google Drive
- **More templates:** supplementary information, the thesis, more journals, reusing mosaic's journal
  rules for figure checks.
- **Packaging** for other people: a signed, self-contained app.
