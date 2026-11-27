const checklist = document.querySelector("#policy-checklist");
if (checklist) {
  const rules = JSON.parse(document.querySelector("#check-rules").textContent);
  const source = document.querySelector("#check-source");
  const editor = document.querySelector("#reply");
  const results = document.querySelector("#check-results");
  const message = document.querySelector("#check-message");

  function renderChecks() {
    const rows = rules[source.value].map(rule => {
      const row = document.createElement("li");
      const label = document.createElement("strong");
      label.textContent = rule.label;
      const status = document.createElement("span");
      const mentioned = new RegExp(rule.pattern, "i").test(editor.value);
      status.textContent = rule.supplied ? "Found in ticket" : mentioned ? "Mentioned in reply" : "Missing from reply";
      row.append(label, status);
      if (!mentioned && !rule.supplied) {
        const add = document.createElement("button");
        add.type = "button";
        add.className = "secondary";
        add.textContent = "Add wording";
        add.setAttribute("aria-label", "Add wording for " + rule.label);
        add.onclick = () => {
          const updated = [editor.value.trimEnd(), rule.suggestion].filter(Boolean).join(" ");
          if (updated.length > editor.maxLength) {
            message.textContent = "Shorten the reply before adding more wording.";
            return;
          }
          editor.value = updated;
          editor.dispatchEvent(new Event("input", { bubbles: true }));
          editor.focus();
          message.textContent = "Added wording for " + rule.label.toLowerCase() + ".";
        };
        row.append(add);
      }
      return row;
    });
    results.replaceChildren(...rows);
  }

  function update() {
    message.textContent = "";
    renderChecks();
  }
  source.addEventListener("change", update);
  editor.addEventListener("input", update);
  renderChecks();
}
