const preview = document.querySelector(".preview");
const hoverMotion = matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
let pointerFrame = 0;
let scrollFrame = 0;

function resetTilt() {
  cancelAnimationFrame(pointerFrame);
  for (const key of ["--tilt-x", "--tilt-y", "--light-x", "--light-y"]) {
    preview.style.removeProperty(key);
  }
}

preview.addEventListener("pointermove", event => {
  if (!hoverMotion.matches || event.pointerType === "touch") return;
  cancelAnimationFrame(pointerFrame);
  pointerFrame = requestAnimationFrame(() => {
    const bounds = preview.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    preview.style.setProperty("--tilt-x", ((0.5 - y) * 9).toFixed(2) + "deg");
    preview.style.setProperty("--tilt-y", ((x - 0.5) * 12).toFixed(2) + "deg");
    preview.style.setProperty("--light-x", (x * 100).toFixed(1) + "%");
    preview.style.setProperty("--light-y", (y * 100).toFixed(1) + "%");
  });
});
preview.addEventListener("pointerleave", resetTilt);
preview.addEventListener("pointercancel", resetTilt);

function updateDepth() {
  if (scrollFrame) return;
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = 0;
    const depth = Math.min(scrollY / 32, 9);
    preview.style.setProperty("--depth", depth.toFixed(2) + "px");
  });
}

function configureMotion() {
  resetTilt();
  window.removeEventListener("scroll", updateDepth);
  cancelAnimationFrame(scrollFrame);
  scrollFrame = 0;
  preview.style.removeProperty("--depth");
  if (hoverMotion.matches) {
    window.addEventListener("scroll", updateDepth, { passive: true });
    updateDepth();
  }
}
configureMotion();
hoverMotion.addEventListener("change", configureMotion);
