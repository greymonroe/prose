// Copying text out of a comment (comments.js's cards, beside the page). Words selected in a card are
// what ⌘C and Edit ▸ Copy copy, though the editor may still have the keyboard and the commented words
// selected (a click on a card selects them). A card's right-click menu (contextmenu.js) offers Copy,
// for those words, and Copy Comment, for the whole of the message under the mouse.

// The words selected in the comment cards under root (both ends in a card, neither in a reply box
// nor on a button), else ""
export function cardSelection(root) {
  const active = document.activeElement;
  if (active && /^(TEXTAREA|INPUT)$/.test(active.tagName)) return "";   // (a reply being typed copies itself)
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return "";
  const range = sel.getRangeAt(0);
  const inCard = (node) => {
    const el = node && (node.nodeType === 1 ? node : node.parentElement);
    const card = el && el.closest(".comment-card");
    return !!card && !!root && root.contains(card) && !el.closest("textarea, input, button");
  };
  return inCard(range.startContainer) && inCard(range.endContainer) ? sel.toString() : "";
}

// A message's words as typed (a handwritten one's, as read from its picture)
export function messageText(msg) {
  const t = msg && msg.querySelector(".comment-text");
  return t ? t.textContent : "";
}

// ⌘C and Edit ▸ Copy: words selected in a card go onto the clipboard as plain text, before the editor
// hears of the copy (its own would copy the words it has selected). Returns a function that undoes it.
export function installCardCopy(root) {
  const onCopy = (e) => {
    const text = cardSelection(root);
    if (!text || !e.clipboardData) return;
    e.clipboardData.setData("text/plain", text);
    e.preventDefault();
    e.stopImmediatePropagation();
  };
  document.addEventListener("copy", onCopy, true);
  return () => document.removeEventListener("copy", onCopy, true);
}
