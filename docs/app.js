document.addEventListener("DOMContentLoaded", () => {
  function start(v) {
    v.muted = true;
    v.play().catch(() => {});
  }

  // Retry at first visibility if the browser deferred playback off screen.
  const observer = "IntersectionObserver" in window && new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!isIntersecting) continue;
      observer.unobserve(target);
      if (target.paused && !target.played.length) start(target);
    }
  });

  for (const v of document.querySelectorAll("video[autoplay]")) {
    start(v);
    if (observer) observer.observe(v);
  }
});

const viewer = document.querySelector("dialog");
const image = viewer.querySelector("img");
if (viewer.showModal) {
  for (const link of document.querySelectorAll("[data-zoom]")) {
    link.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const preview = link.querySelector("img");
      image.src = preview.currentSrc || preview.src;
      image.alt = preview.alt;
      image.classList.remove("large");
      viewer.showModal();
    });
  }
  image.addEventListener("click", () => image.classList.toggle("large"));
  viewer.addEventListener("click", event => {
    if (event.target === viewer) viewer.close();
  });
}
