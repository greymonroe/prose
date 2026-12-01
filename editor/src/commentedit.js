// Editing and deleting your own comments (comments.js draws the Edit and Delete links and the edit
// box): whose a message is, an id for each message, an edit or a deletion made (and taken back),
// and, for Combine, a co-author's older copy of a thread matched message by message, so an edited
// message's old text and a deleted reply don't come back. (Browser-free: the tests import it.)
//
// A message: {id, author, authorId?, date, text, image?, edited?, earlier?}
//   id        its own, kept for good (given to messages that have none when they're shown or loaded)
//   authorId  the id of the prose that typed it (prefs.user_id): yours stay yours if you change
//             your name in Preferences
//   edited    when it was last edited (ISO); its date stays the one it was written on
//   earlier   a short fingerprint of each text it had before (not the text: what you took out
//             isn't kept in the file), so a co-author's older copy of it is known for what it is
// A thread may have removed: [{id, h}], the replies deleted from it (id and fingerprint), so Combine
// doesn't bring them back from an older copy.

// What a message says, as compared: prose's Word-file prefix ("(was: …) ", "(text deleted: “…”) ")
// taken off, spaces as one
export const said = (m) => String((m && typeof m === "object" ? m.text : m) || "").replace(/^\((?:was: .*?|text deleted: “.*?”)\) /s, "").replace(/\s+/g, " ").trim();

// A fingerprint of a text (FNV-1a, 32 bits), as compared (said)
export function textHash(m) {
  const s = said(m);
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h.toString(36);
}

const nameKey = (s) => String(s || "").trim().replace(/\s+/g, " ").toLowerCase();

// Whether a message is yours, me = {name, id}: typed in this prose (its authorId, whatever name it
// carries), or under your name (spaces at the ends and capitals don't matter): imported comments
// under your name count. A message with no author (an anonymous PDF note) is nobody's.
export function isMine(m, me = {}) {
  if (!m || !nameKey(m.author)) return false;
  if (me.id && m.authorId && m.authorId === me.id) return true;
  return !!nameKey(me.name) && nameKey(m.author) === nameKey(me.name);
}

export const newMessageId = () => `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

// Every message given an id if it has none (kept from then on: saved with it). How many were given
export function ensureIds(threads) {
  let n = 0;
  for (const t of Object.values(threads || {})) for (const m of (t && t.thread) || []) if (m && !m.id) { m.id = newMessageId(); n++; }
  return n;
}

export const findMessage = (thread, msgId) => ((thread && thread.thread) || []).find((m) => m.id === msgId) || null;

// An edit: the message's text changed, marked edited (when), the old text's fingerprint kept.
// Returns the message as it was (to take it back: putBack), or null if nothing changed
export function editMessage(thread, msgId, text, now = new Date().toISOString()) {
  const m = findMessage(thread, msgId);
  if (!m || m.text === text) return null;
  const before = { ...m, ...(m.earlier ? { earlier: [...m.earlier] } : {}) };
  const h = textHash(m);
  m.earlier = [...(m.earlier || []).filter((x) => x !== h), h];
  m.text = text;
  m.edited = now;
  return before;
}

// A message put back as it was (an edit taken back), every field
export function putBack(thread, before) {
  const m = findMessage(thread, before.id);
  if (!m) return false;
  for (const k of Object.keys(m)) delete m[k];
  Object.assign(m, before);
  return true;
}

// A reply deleted (not the first message: that's the whole comment): {index, msg}, or null.
// Its id and fingerprint kept on the thread (removed), for Combine
export function removeMessage(thread, msgId) {
  const list = (thread && thread.thread) || [];
  const index = list.findIndex((m) => m.id === msgId);
  if (index < 1) return null;
  const [msg] = list.splice(index, 1);
  thread.removed = [...(thread.removed || []), { id: msg.id, h: textHash(msg) }];
  return { index, msg };
}

// A deleted reply put back where it was
export function restoreMessage(thread, { index, msg }) {
  thread.thread.splice(Math.min(index, thread.thread.length), 0, msg);
  thread.removed = (thread.removed || []).filter((r) => r.id !== msg.id);
  if (!thread.removed.length) delete thread.removed;
}

// Whether a co-author's first message is the same message as one of yours: the same id, or the
// same words (theirs may be an older copy of yours, from before you edited it)
export function sameFirst(ours, theirs) {
  if (!ours || !theirs) return false;
  if (ours.id && theirs.id && ours.id === theirs.id) return true;
  if (ours.author && theirs.author && nameKey(ours.author) !== nameKey(theirs.author)) return false;
  return said(ours) === said(theirs) || (ours.earlier || []).includes(textHash(theirs));
}

// A co-author's copy of one of your threads, matched message by message: {messages: their messages
// you don't have (to add), edits: [{msgId, text, edited, earlier}] (a message of theirs they edited
// after your copy of it)}. A message is one you have if it has the same id, the same words, or
// words it had before an edit; a reply you deleted (removed) stays deleted.
export function threadNews(ours, theirs) {
  const mine = (ours && ours.thread) || [];
  const ids = new Map(mine.filter((m) => m.id).map((m) => [m.id, m]));
  const gone = new Set(((ours && ours.removed) || []).flatMap((r) => [r.id && `id:${r.id}`, r.h && `h:${r.h}`]).filter(Boolean));
  const words = new Set(mine.map(said));
  const before = new Set(mine.flatMap((m) => m.earlier || []));
  const messages = [], edits = [];
  ((theirs && theirs.thread) || []).forEach((m, k) => {
    if (m.id && ids.has(m.id)) {
      const o = ids.get(m.id);
      // (the same message, edited since by them: theirs is newer)
      if (m.text !== o.text && m.edited && (!o.edited || m.edited > o.edited)) edits.push({ msgId: o.id, text: m.text, edited: m.edited, earlier: m.earlier || [] });
      return;
    }
    if (k === 0) return;   // (the first message: the thread's own, matched already)
    if ((m.id && gone.has(`id:${m.id}`)) || gone.has(`h:${textHash(m)}`)) return;
    if (words.has(said(m)) || before.has(textHash(m))) return;
    messages.push({ ...m });
  });
  return { messages, edits };
}

// Their news put into your thread (Combine): new messages at the end, their edits made
export function applyNews(thread, { messages = [], edits = [] } = {}) {
  for (const e of edits) {
    const m = findMessage(thread, e.msgId);
    if (!m) continue;
    const h = textHash(m);
    m.earlier = [...new Set([...(m.earlier || []), ...e.earlier, h])].filter((x) => x !== textHash(e.text));
    m.text = e.text;
    m.edited = e.edited;
  }
  thread.thread.push(...messages);
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// When it was edited, as the mark's tooltip says it: "16 Nov 20:41" (the year too if not this year)
export function editedWhen(iso, now = new Date()) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const two = (n) => String(n).padStart(2, "0");
  return `${d.getDate()} ${MONTHS[d.getMonth()]}${d.getFullYear() !== now.getFullYear() ? ` ${d.getFullYear()}` : ""} ${two(d.getHours())}:${two(d.getMinutes())}`;
}
