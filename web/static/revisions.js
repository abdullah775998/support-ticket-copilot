// Mutations use the same workspace cookie and optimistic revision as the ticket editor.
async function revisionRequest(path, data) {
  const response = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-Review-Request": "1"},
    body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Check the form and retry.");
  return result;
}

const revisionForm = document.querySelector("#revision-form");
const statusLine = document.querySelector("#action-message");
async function withButton(button, operation) {
  button.disabled = true;
  statusLine.textContent = "Working…";
  try {
    await operation();
  } catch (error) {
    statusLine.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

if (revisionForm) {
  const editor = document.querySelector("#markdown");
  const publish = document.querySelector("#publish");
  const preview = document.querySelector("#preview-diff");
  let reviewed;
  function invalidate() {
    reviewed = null;
    publish.hidden = true;
    preview.replaceChildren();
    statusLine.textContent = "";
  }
  editor.oninput = invalidate;
  document.querySelector("#upload").onchange = async event => {
    const file = event.target.files[0];
    if (!file) return;
    invalidate();
    if (file.size > 160000) { statusLine.textContent = "Choose a smaller Markdown file."; return; }
    try {
      const text = await file.text();
      if (text.length > editor.maxLength) throw new Error("Document exceeds 40,000 characters.");
      editor.value = text;
      invalidate();
    } catch (error) { statusLine.textContent = error.message; }
  };
  revisionForm.onsubmit = event => {
    event.preventDefault();
    invalidate();
    const data = {version: Number(revisionForm.dataset.version), document: revisionForm.dataset.document, markdown: editor.value};
    withButton(event.submitter, async () => {
      const result = await revisionRequest("/api/policies/preview", data);
      if (editor.value !== data.markdown) return;
      for (const change of result.changes) {
        const heading = document.createElement("h3");
        heading.textContent = change.heading;
        const diff = document.createElement("p");
        diff.className = "policy-diff";
        for (const [op, chunk] of change.chunks) {
          const part = document.createElement(op === "same" ? "span" : op);
          part.textContent = chunk;
          diff.append(part);
        }
        preview.append(heading, diff);
      }
      reviewed = data;
      publish.hidden = false;
      statusLine.textContent = "Review the highlighted changes before publishing.";
    });
  };
  publish.onclick = () => withButton(publish, async () => {
    if (!reviewed) return;
    await revisionRequest("/api/policies/publish", reviewed);
    location.assign("/policy-versions?document=" + encodeURIComponent(revisionForm.dataset.document));
  });
}

const annotation = document.querySelector("#annotation");
if (annotation) annotation.onsubmit = event => {
  event.preventDefault();
  withButton(event.submitter, async () => {
    await revisionRequest("/api/tickets/" + annotation.dataset.id + "/feedback", {
      version: Number(annotation.dataset.version), correct_category: document.querySelector("#correct-category").value,
      correct_source: document.querySelector("#correct-source").value, missing_detail: document.querySelector("#missing-detail").value
    });
    location.assign("/feedback");
  });
};

const experimentButton = document.querySelector("#experiment");
if (experimentButton) experimentButton.onclick = () => withButton(experimentButton, async () => {
  const r = await revisionRequest("/api/feedback/experiment", {});
  statusLine.textContent = `Original: ${r.baseline}/${r.total}. Candidate: ${r.candidate}/${r.total}. Eligible corrected tickets: ${r.corrections}.`;
});
