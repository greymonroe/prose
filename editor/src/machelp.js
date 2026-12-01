// The Mac's own writing help: macOS 27's underlines under words it would change (Always-On
// Proofreading), spelling corrected as you type, its text replacements and smart quotes, and inline
// predictions. Off in prose's document, comment boxes and fields, since prose has its own
// (AutoCorrect, smart quotes, Tab completion, the grammar check); Settings ▸ "Use the Mac's own
// writing help" turns it back on. The red spelling underlines and right-click Writing Tools stay.
//
// The window's side (WebKit's typing settings, Always-On Proofreading) is Python's:
// prose/app/macwriting.py, told when the setting is saved. The page's side is the
// writingsuggestions attribute (the Mac's inline predictions): on <html>, inherited, and copied to
// a text box when it's focused (completion.js noWritingSuggestions). (Browser-free: the tests
// import it.)

export const PREF = "macWritingHelp";

// Whether the Mac's own writing help is on (off unless switched on)
export function macHelpOn(prefs) { return !!prefs && prefs[PREF] === true; }

// The writingsuggestions attribute's value for these settings
export function suggestionsValue(prefs) { return macHelpOn(prefs) ? "true" : "false"; }

// The page and every text box in it as the setting has it now
export function applyToPage(prefs, doc = typeof document !== "undefined" ? document : null) {
  if (!doc) return;
  const v = suggestionsValue(prefs);
  doc.documentElement.setAttribute("writingsuggestions", v);
  for (const el of doc.querySelectorAll("input, textarea, [contenteditable], math-field")) {
    if (el.getAttribute("writingsuggestions") !== v) el.setAttribute("writingsuggestions", v);
  }
}

// Settings' switch (on a Mac only), and what it saves
export function settingsHTML(prefs, isMac) {
  if (!isMac) return "";
  return `<h3>The Mac's writing help</h3><label class="check"><input type="checkbox" class="mac-help" ${macHelpOn(prefs) ? "checked" : ""}> Use the Mac's own writing help as you type: its suggestions underlined under words, spelling corrected as you type, predicted words, and the Mac's text replacements and smart quotes. Off, prose's own AutoCorrect, smart quotes, Tab completion and grammar check do these. The red spelling underlines and right-click Writing Tools work either way.</label>`;
}

export function fromSettings(body) {
  const box = body && body.querySelector(".mac-help");
  return box ? { [PREF]: box.checked } : {};
}
