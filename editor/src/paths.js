// File paths on every system: "/" or "\" between folders (a Windows path, C:\Users\…\Paper.pwf)

export const baseName = (p) => String(p || "").split(/[\\/]/).pop();
// A name and the one of these extensions it ends with (any case), or "" (prose's documents: .pwf
// and the older .prose, app info's docExts; mosaic's: .mff, .mosaic, .figasm, its mosaicExts)
export const splitExt = (p, exts = []) => {
  const s = String(p || ""), ext = exts.find((e) => s.toLowerCase().endsWith(String(e).toLowerCase()));
  return ext ? [s.slice(0, s.length - ext.length), s.slice(s.length - ext.length)] : [s, ""];
};
export const dirName = (p) => String(p || "").replace(/[\\/][^\\/]*$/, "");
export const isAbsolute = (p) => /^(?:[A-Za-z]:[\\/]|[\\/])/.test(String(p || ""));
// (a file in a folder, with the folder's own separator)
export const joinPath = (dir, name) => (dir ? `${dir}${dir.includes("\\") && !dir.includes("/") ? "\\" : "/"}${name}` : name);
