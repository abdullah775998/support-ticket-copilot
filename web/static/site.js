const $ = (s) => document.querySelector(s);
const sample = $("#sample");
if (sample)
  sample.onchange = () => {
    $("#ticket").value = sample.value;
  };
let busy = false;
async function submit(path, method, body, destination) {
  if (busy) return;
  busy = true;
  const status = $(".feedback");
  status.dataset.state = "busy";
  status.textContent = "Working…";
  const controls = [...document.querySelectorAll("button, textarea, select")];
  controls.forEach((el) => (el.disabled = true));
  try {
    const response = await fetch(path, {
      method,
      headers: { "Content-Type": "application/json", "X-Review-Request": "1" },
      body: JSON.stringify(body),
    });
    const result = response.status === 204 ? {} : await response.json();
    if (!response.ok)
      throw new Error(
        typeof result.detail === "string"
          ? result.detail
          : "Check the text and try again.",
      );
    location.assign(destination(result));
  } catch (e) {
    status.dataset.state = "error";
    status.textContent = e.message;
    controls.forEach((el) => (el.disabled = false));
    busy = false;
  }
}
const create = $("#new-ticket");
if (create)
  create.onsubmit = (e) => {
    e.preventDefault();
    submit(
      "/api/tickets",
      "POST",
      { id: create.dataset.id, ticket: $("#ticket").value },
      (r) => "/workspace/" + r.id,
    );
  };
const review = $("#review");
if (review) {
  const path = "/api/tickets/" + review.dataset.id,
    version = Number(review.dataset.version);
  const reload = () => location.pathname;
  $("#reply-form").onsubmit = (e) => {
    e.preventDefault();
    submit(
      path + "/reply",
      "PUT",
      {
        version,
        reply: $("#reply").value,
        approve: e.submitter?.value === "approve",
      },
      reload,
    );
  };
  const refresh = $("#refresh-evidence");
  if (refresh) refresh.onclick = () => {
    const reply = $("#reply");
    if (reply.value !== reply.defaultValue && !confirm("Refresh using your last saved reply and discard unsaved edits?")) return;
    submit(path + "/refresh", "POST", { version, handbook_version: Number(refresh.dataset.handbook) }, reload);
  };
  const generate = $("#generate");
  if (generate) {
    const confirmation = $("#confirm-draft");
    const requestDraft = () => submit(path + "/draft", "POST", { version }, reload);
    generate.onclick = () => {
      if (!$("#reply").value.trim()) return requestDraft();
      confirmation.returnValue = "";
      confirmation.showModal();
    };
    confirmation.addEventListener("close", () => {
      if (confirmation.returnValue === "replace") requestDraft();
    });
  }
  $("#delete").onclick = () =>
    submit(path, "DELETE", { version }, () => "/workspace");
}

if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        entry.target.classList.add("in-view");
        observer.unobserve(entry.target);
      }
    }
  }, { threshold: 0.12 });
  document.querySelectorAll("[data-reveal]").forEach(element => observer.observe(element));
}
