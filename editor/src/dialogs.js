// Small dialogs in the window (the web view's own alert/confirm can't be styled or named).

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// A dialog with a body and buttons; resolves with the chosen button's value (null if dismissed).
// validate(value, dlg): for the primary button, a message to show instead of closing (or null)
export function openDialog({ title, body, buttons = [{ label: "OK", value: true, primary: true }], width = 460, onOpen, validate }) {
  return new Promise((resolve) => {
    const dlg = document.createElement("dialog");
    dlg.className = "prose-dialog";
    dlg.style.width = `${width}px`;
    dlg.innerHTML = `<h2>${esc(title)}</h2><div class="dialog-body"></div><p class="dialog-error" hidden></p><div class="dialog-buttons"></div>`;
    const bodyEl = dlg.querySelector(".dialog-body");
    if (typeof body === "string") bodyEl.innerHTML = body;
    else if (body) bodyEl.appendChild(body);
    const btns = dlg.querySelector(".dialog-buttons");
    let done = false;
    const finish = (value) => {
      if (done) return;
      done = true;
      dlg.close();
      dlg.remove();
      resolve(value);
    };
    let checking = false;
    const choose = async (b) => {
      const value = typeof b.value === "function" ? b.value(dlg) : b.value;
      if (validate && b.primary) {
        if (checking) return;
        checking = true;
        let problem = null;
        try { problem = await validate(value, dlg); } finally { checking = false; }
        if (problem) {
          const err = dlg.querySelector(".dialog-error");
          err.textContent = problem;
          err.hidden = false;
          return;
        }
      }
      finish(value);
    };
    for (const b of buttons) {
      const el = document.createElement("button");
      el.textContent = b.label;
      if (b.primary) el.className = "primary";
      el.onclick = () => choose(b);
      btns.appendChild(el);
    }
    dlg.addEventListener("cancel", (e) => { e.preventDefault(); finish(null); });
    dlg.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && e.target.tagName !== "TEXTAREA" && !e.target.closest("math-field")) {
        const primary = buttons.find((b) => b.primary);
        if (primary) { e.preventDefault(); choose(primary); }
      }
    });
    document.body.appendChild(dlg);
    dlg.showModal();
    if (onOpen) onOpen(dlg, finish);
    else {
      const first = dlg.querySelector("input, textarea, select, math-field");
      if (first) first.focus();
    }
  });
}

export function message(title, text, label = "OK") {
  return openDialog({ title, body: `<p>${esc(text)}</p>`, buttons: [{ label, value: true, primary: true }] });
}

// Save changes first? "save" | "discard" | null (cancel)
export function askSave(name) {
  return openDialog({
    title: `Save the changes to “${name}”?`,
    body: "<p>Your changes will be lost if you don't save them.</p>",
    buttons: [{ label: "Don't Save", value: "discard" }, { label: "Cancel", value: null }, { label: "Save", value: "save", primary: true }],
  });
}

export function ask(title, label, value = "", placeholder = "") {
  return openDialog({
    title,
    body: `<label class="field">${esc(label)}<input type="text" value="${esc(value)}" placeholder="${esc(placeholder)}"></label>`,
    buttons: [{ label: "Cancel", value: null }, { label: "OK", value: (d) => d.querySelector("input").value, primary: true }],
  });
}

export { esc };
