// Shortcuts as each system writes them: ⌘B on a Mac, Ctrl+B on Windows and Linux (prose's keys
// are ProseMirror's "Mod-…": ⌘ on a Mac, Ctrl elsewhere). The equation's ⌃= is Alt+= off the Mac,
// as in Word for Windows, since Ctrl+= is subscript there.

export const IS_MAC = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");

const IS_WINDOWS = typeof navigator !== "undefined" && /Win/.test(navigator.platform || navigator.userAgent || "");
// The system's file browser, as its buttons name it: Finder, Explorer, the folder
export const FILES_APP = IS_MAC ? "the Finder" : IS_WINDOWS ? "File Explorer" : "the file manager";
export const SHOW_IN = IS_MAC ? "Show in Finder" : IS_WINDOWS ? "Show in Explorer" : "Show in Folder";

export function keyLabel(k, mac = IS_MAC) {
  if (!k || mac) return k || "";
  if (k === "⌃=") return "Alt+=";
  const mods = [];
  let rest = String(k);
  for (const [sym, name] of [["⌃", "Ctrl"], ["⌘", "Ctrl"], ["⌥", "Alt"], ["⇧", "Shift"]]) {
    if (rest.includes(sym)) { if (!mods.includes(name)) mods.push(name); rest = rest.split(sym).join(""); }
  }
  rest = rest.replace("↩", "Enter").replace("⌫", "Backspace").replace("−", "-").replace("⎋", "Esc");
  return [...mods, rest].join("+");
}
