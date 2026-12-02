// The Claude pane (Review ▸ Ask Claude, ⌥⌘K, right-click ▸ Ask Claude…; a comment card's Ask
// Claude: answerComment), beside the page as the
// Thesaurus is. Select a passage, say what you want ("tighten this", "clearer for a general
// reader"), and Claude's version comes into the document as tracked changes by "Claude", to
// accept or reject like a co-author's (claude.js). A follow-up ("shorter still") continues the
// same conversation: Claude's new version replaces its last one, as long as the passage hasn't
// been changed since (else a new conversation starts from the passage as it is).
//
// Claude is the person's own Claude Code, started with no tools (prose/app/claude.py): it sees
// the passage, the paragraphs either side, the title and the journal, and nothing else.

import { Plugin, PluginKey } from "prosemirror-state";
import { suggestChangesKey } from "@handlewithcare/prosemirror-suggest-changes";
import { call } from "./rpc.js";
import { CLAUDE, passageOf, passageIn, passageForClaude, contextAround, rewritePassage, commentReply, hasPassage } from "./claude.js";
import { commentSpans } from "./anchors.js";
import { acceptIds, rejectIds } from "./track.js";

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const QUICK = [["Tighten", "Tighten this: fewer words, same meaning."], ["Clearer", "Make this clearer and easier to follow."],
  ["Grammar", "Fix grammar, spelling and punctuation only."], ["Shorter", "Shorten this by about a third."]];
// (Claude Code's own reminders that sometimes come before the reply)
const cleanNote = (s) => String(s || "").replace(/<system-reminder>[\s\S]*?<\/system-reminder>/g, "").trim();

// Where the conversation's paragraphs are now: each one's start, followed through every edit
export const claudeKey = new PluginKey("claudePassage");
export function claudePlugin() {
  return new Plugin({
    key: claudeKey,
    state: {
      init: () => null,
      apply(tr, value) {
        const set = tr.getMeta(claudeKey);
        if (set !== undefined) return set;
        if (!value || !tr.docChanged) return value;
        const starts = value.starts.map((p) => { const r = tr.mapping.mapResult(p, 1); return r.deletedAfter ? null : r.pos; });
        return starts.includes(null) ? null : { starts };
      },
    },
  });
}

export class ClaudePane {
  constructor(app, el) {
    this.app = app;
    this.el = el;
    this.conv = null;      // {originals: [node], applied: [node] | null, session, ids: [suggestion ids]}
    this.run = null;       // the run going on: {id, since}
    this.info = null;
    el.innerHTML = `<div class="cl-head"><b>Claude</b><span class="cl-what"></span>
        <button class="cl-new" title="Start again with the passage selected now">New</button>
        <button class="cl-close" title="Close (⌥⌘K)">✕</button></div>
      <div class="cl-log" aria-live="polite"></div>
      <div class="cl-ask">
        <div class="cl-quick">${QUICK.map(([l, r]) => `<button data-req="${esc(r)}">${l}</button>`).join("")}</div>
        <textarea class="cl-input" rows="3" placeholder="What should Claude do with the selected text?" aria-label="Request for Claude"></textarea>
        <div class="cl-row"><span class="cl-hint">⌘↩ to send · changes come in tracked as “${CLAUDE}”</span>
          <button class="cl-stop" hidden>Stop</button><button class="cl-send">Ask Claude</button></div>
      </div>`;
    this.log = el.querySelector(".cl-log");
    this.input = el.querySelector(".cl-input");
    this.what = el.querySelector(".cl-what");
    el.querySelector(".cl-close").onclick = () => this.close();
    el.querySelector(".cl-new").onclick = () => { this.reset(); this.say("note", "A new conversation: select a passage and ask."); this.input.focus(); };
    el.querySelector(".cl-send").onclick = () => this.ask(this.input.value);
    el.querySelector(".cl-stop").onclick = () => this.stop();
    for (const b of el.querySelectorAll(".cl-quick button")) b.onclick = () => this.ask(b.dataset.req);
    this.input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); this.ask(this.input.value); }
      if (e.key === "Escape") { e.preventDefault(); this.close(); }
    });
  }

  get visible() { return document.body.classList.contains("show-claude"); }
  get busy() { return !!this.run; }

  toggle() { if (this.visible) this.close(); else this.open(); }

  async open() {
    document.body.classList.add("show-claude");
    this.app.layoutSoon?.();
    this.app.refreshUI?.();
    this.showPassage();
    this.input.focus();
    this.info = await call("claude_info").catch(() => ({ available: false }));
    if (!this.info.available && !this.log.querySelector(".cl-missing")) {
      this.say("missing", "Claude needs Claude Code installed and signed in on this computer (claude.com/code). prose uses it as it is, with your own account; nothing else to set up.");
    }
  }

  close() {
    document.body.classList.remove("show-claude");
    this.app.layoutSoon?.();
    this.app.refreshUI?.();
    this.app.view.focus();
  }

  reset() {
    this.conv = null;
    this.app.view.dispatch(this.app.view.state.tr.setMeta(claudeKey, null).setMeta("addToHistory", false));
    this.log.innerHTML = "";
    this.showPassage();
  }

  // What a request would go to: the conversation's passage, else the selection's
  showPassage() {
    const p = this.target();
    this.what.textContent = p.blocks ? ` · ${p.follow ? "following up on " : ""}${p.blocks.length} paragraph${p.blocks.length === 1 ? "" : "s"}` : "";
  }

  // The passage a request is for: the conversation's while the selection is in it (or empty),
  // else the selection's (a new conversation)
  target() {
    const state = this.app.view.state;
    const kept = claudeKey.getState(state);
    if (this.conv && kept) {
      const { from, to, empty } = state.selection;
      const blocks = kept.starts.map((pos, i) => ({ pos, node: state.doc.nodeAt(pos), was: (this.conv.applied || this.conv.originals)[i] }));
      const same = blocks.every((b) => b.node && b.node.eq(b.was));
      const inside = empty || blocks.some((b) => from < b.pos + b.node.nodeSize && to > b.pos);
      if (same && inside) return { blocks, follow: true };
    }
    return passageOf(state);
  }

  say(kind, html) {
    const div = document.createElement("div");
    div.className = `cl-msg cl-${kind}`;
    div.innerHTML = html;
    this.log.append(div);
    this.log.scrollTop = this.log.scrollHeight;
    return div;
  }

  // A comment answered (its card's Ask Claude): the paragraphs it's on, its thread; Claude's reply
  // goes in the thread as Claude's, and the change it asks for, if any, into the text as usual
  async answerComment(id) {
    if (this.busy) { this.app.flash("Claude is still working on the last request"); return; }
    const state = this.app.view.state;
    const span = commentSpans(state.doc).get(id);
    const t = this.app.comments.threads[id];
    if (!span || span.from == null || !t?.thread.length) { this.app.flash("That comment isn't on any words in the text"); return; }
    let p = passageIn(state, span.from, span.to);
    let readonly = false;
    if (p.error) {
      if (!p.tracked) { this.app.flash(p.error, 6000); return; }
      p = { blocks: p.tracked };   // (tracked changes in it: Claude replies, the text stays)
      readonly = true;
    }
    await this.open();
    this.conv = { originals: p.blocks.map((b) => b.node), applied: null, session: null, ids: [], comment: { id, on: span.text, readonly } };
    this.log.innerHTML = "";
    this.app.view.dispatch(state.tr.setMeta(claudeKey, { starts: p.blocks.map((b) => b.pos) }).setMeta("addToHistory", false));
    this.say("note", `Answering ${esc(t.thread[0].author || "a")}'s comment on “${esc(span.text.slice(0, 60))}${span.text.length > 60 ? "…" : ""}”.`);
    await this.ask("Answer this comment.", { blocks: p.blocks, follow: true });
  }

  async ask(request, preset = null) {
    request = String(request || "").trim();
    if (!request || this.busy) return;
    if (!this.info) this.info = await call("claude_info").catch(() => ({ available: false }));
    if (!this.info.available) { this.app.flash("Claude Code isn't installed (or prose can't find it): see claude.com/code", 6000); return; }
    const p = preset || this.target();
    if (p.error) { this.app.flash(p.error, 6000); return; }
    const state = this.app.view.state;
    if (!p.follow) {
      // A new conversation: this passage as it is now
      this.conv = { originals: p.blocks.map((b) => b.node), applied: null, session: null, ids: [] };
      this.log.innerHTML = "";
      this.app.view.dispatch(state.tr.setMeta(claudeKey, { starts: p.blocks.map((b) => b.pos) }).setMeta("addToHistory", false));
    }
    const conv = this.conv;
    this.input.value = "";
    this.say("you", esc(request));
    const working = this.say("working", "Claude is working…");
    const t0 = Date.now();
    const tick = setInterval(() => { working.textContent = `Claude is working… ${Math.round((Date.now() - t0) / 1000)} s`; }, 1000);
    this.setBusy(true);
    let st = null;
    try {
      const blocks = p.blocks.map((b, i) => ({ pos: b.pos, node: conv.originals[i] }));
      const ctx = conv.session ? {} : this.context(state, p.blocks.map((b, i) => ({ pos: b.pos, node: conv.originals[i] })));
      if (!conv.session) Object.assign(ctx, passageForClaude(blocks));
      const c = conv.comment;
      if (c && !conv.session) {
        const thread = this.app.comments.threads[c.id]?.thread || [];
        ctx.comment = { on: c.on, readonly: c.readonly, thread: thread.map((m) => ({ author: m.author, text: m.text || (m.image ? "(a drawing)" : "") })) };
      }
      const { run } = await call("claude_start", ctx, request, conv.session, c ? "comment" : "edit");
      this.run = { id: run, since: 0 };
      for (;;) {
        st = await call("claude_poll", run, this.run.since, 2);
        if (!st || st.status !== "running") break;
        this.run.since = st.next;
      }
    } catch (e) {
      st = { status: "error", events: [{ kind: "error", text: e.message }] };
    } finally {
      clearInterval(tick);
      working.remove();
      this.run = null;
      this.setBusy(false);
    }
    if (!st) { this.say("error", "Claude's run was lost"); return; }
    if (st.session_id) conv.session = st.session_id;
    if (st.status === "stopped") { this.say("note", "Stopped: nothing was changed."); return; }
    if (st.status !== "done") {
      const err = (st.events || []).filter((e) => e.kind === "error").map((e) => e.text).pop() || "Claude stopped with an error";
      this.say("error", esc(err));
      return;
    }
    this.take(st.reply, conv);
  }

  // Claude's version into the document, in place of the passage (or of its last version)
  take(reply, conv) {
    const view = this.app.view;
    if (conv.comment) {
      // Its answer in the comment's thread; the text changed only when it sent a passage
      const { reply: answer, rest } = commentReply(cleanNote(reply));
      if (answer && this.app.comments.postAs(conv.comment.id, CLAUDE, answer)) this.say("claude", `<p>${esc(answer)}</p><p class="cl-count">Replied in the comment.</p>`);
      if (conv.comment.readonly || !hasPassage(rest)) {
        if (!answer) this.say(rest ? "claude" : "error", rest ? esc(rest) : "Claude sent nothing back");
        this.say("note", conv.comment.readonly ? "The text has tracked changes, so Claude only replied." : "No change to the text.");
        return;
      }
      reply = rest.replace(/^[\s\S]*?(?=<passage>)/i, "");   // (what it said is in the thread already)
    }
    const kept = claudeKey.getState(view.state);
    if (this.conv !== conv || !kept) { this.say("error", "The passage was deleted or changed while Claude worked: nothing was changed."); return; }
    const now = kept.starts.map((pos) => view.state.doc.nodeAt(pos));
    const was = conv.applied || conv.originals;
    if (now.some((n, i) => !n || !n.eq(was[i]))) {
      this.say("error", "You changed the passage while Claude worked, so its version wasn't put in. Ask again (or New, to start from it as it is now).");
      return;
    }
    const res = rewritePassage(kept.starts.map((pos, i) => ({ pos, node: conv.originals[i] })), reply,
      { date: new Date().toISOString(), next: (() => { let n = this.app.nextSuggestionId(); return () => n++; })() });
    const note = cleanNote(res.note);
    if (res.error) {
      if (note) this.say("claude", esc(note));
      this.say("error", esc(res.error));
      return;
    }
    const tr = view.state.tr;
    for (let i = kept.starts.length - 1; i >= 0; i--) tr.replaceWith(kept.starts[i], kept.starts[i] + now[i].nodeSize, res.blocks[i].node);
    const starts = kept.starts.map((p) => tr.mapping.map(p, 1));
    // (one change, one Undo; the marks are Claude's own, not turned into the person's suggestions)
    view.dispatch(tr.setMeta(suggestChangesKey, { skip: true }).setMeta(claudeKey, { starts }).scrollIntoView());
    conv.applied = res.blocks.map((b) => b.node);
    conv.ids = idsIn(conv.applied);
    const msg = this.say("claude", `${note ? `<p>${esc(note)}</p>` : ""}<p class="cl-count">${res.changes
      ? `${res.changes} change${res.changes === 1 ? "" : "s"}, tracked as “${CLAUDE}”.` : "No changes."}</p>`);
    if (res.changes) {
      const row = document.createElement("div");
      row.className = "cl-actions";
      row.innerHTML = `<button class="cl-accept">Accept these</button><button class="cl-reject">Reject these</button>`;
      const ids = conv.ids.slice();
      const done = (cmd, what) => () => {
        cmd(ids)(this.app.view.state, (t) => this.app.view.dispatch(t));
        row.replaceWith(Object.assign(document.createElement("p"), { className: "cl-done", textContent: what }));
        this.app.view.focus();
      };
      row.querySelector(".cl-accept").onclick = done(acceptIds, "Accepted.");
      row.querySelector(".cl-reject").onclick = done(rejectIds, "Rejected.");
      msg.append(row);
    }
    this.showPassage();
  }

  context(state, blocks) {
    const doc = state.doc;
    let title = "", section = "";
    doc.forEach((n) => { if (n.type.name === "title" && !title) title = n.textContent.trim(); });
    doc.nodesBetween(0, blocks[0].pos, (n) => { if (n.type.name === "heading") section = n.textContent.trim(); return !n.isTextblock; });
    let journal = "";
    try { journal = this.app.journal()?.name || ""; } catch { journal = ""; }
    return { title, section, journal, ...contextAround(state, blocks) };
  }

  setBusy(on) {
    this.el.querySelector(".cl-send").disabled = on;
    this.el.querySelector(".cl-stop").hidden = !on;
    for (const b of this.el.querySelectorAll(".cl-quick button")) b.disabled = on;
  }

  async stop() {
    if (this.run) await call("claude_stop", this.run.id).catch(() => {});
  }
}

const idsIn = (nodes) => {
  const ids = new Set();
  for (const node of nodes) node.descendants((n) => { for (const m of n.marks) if (m.type.name === "insertion" || m.type.name === "deletion") ids.add(m.attrs.id); return true; });
  return [...ids];
};
