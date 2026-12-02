const preview = document.querySelector(".preview");
const finePointer = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
let lightFrame = 0;

function resetLight() {
  cancelAnimationFrame(lightFrame);
  preview.style.removeProperty("--light-x");
  preview.style.removeProperty("--light-y");
}

preview.addEventListener("pointermove", event => {
  if (!finePointer.matches || event.pointerType === "touch") return;
  cancelAnimationFrame(lightFrame);
  lightFrame = requestAnimationFrame(() => {
    const bounds = preview.getBoundingClientRect();
    preview.style.setProperty("--light-x", (event.clientX - bounds.left) / bounds.width * 100 + "%");
    preview.style.setProperty("--light-y", (event.clientY - bounds.top) / bounds.height * 100 + "%");
  });
});
preview.addEventListener("pointerleave", resetLight);
preview.addEventListener("pointercancel", resetLight);
finePointer.addEventListener("change", resetLight);
