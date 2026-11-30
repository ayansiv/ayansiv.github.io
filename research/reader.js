(() => {
  const contents = document.querySelector(".contents");
  const links = Array.from(contents.querySelectorAll("a"));
  const sections = links.map(link => document.getElementById(link.hash.slice(1)));
  const currentTitle = document.getElementById("current-section");
  const progress = document.querySelector(".reading-progress span");
  const compact = window.matchMedia("(max-width: 55rem)");
  let active = -1;
  let scheduled = false;

  function updateReadingPosition() {
    scheduled = false;
    const offset = compact.matches ? contents.querySelector("summary").offsetHeight + 20 : 56;
    let index = 0;
    for (let i = 1; i < sections.length; i++) {
      if (sections[i].getBoundingClientRect().top > offset) break;
      index = i;
    }
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) {
      index = sections.length - 1;
    }
    if (index !== active) {
      if (active >= 0) links[active].removeAttribute("aria-current");
      links[index].setAttribute("aria-current", "location");
      currentTitle.textContent = sections[index].querySelector("h2").lastChild.textContent;
      active = index;
    }
    const first = sections[0].getBoundingClientRect().top;
    const last = sections[sections.length - 1].getBoundingClientRect().bottom;
    const distance = Math.max(1, last - first - window.innerHeight + offset);
    const fraction = Math.min(1, Math.max(0, (offset - first) / distance));
    progress.style.transform = "scaleX(" + fraction + ")";
  }

  function scheduleUpdate() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(updateReadingPosition);
  }

  function setContentsMode() {
    contents.open = !compact.matches;
    scheduleUpdate();
  }
  contents.addEventListener("click", event => {
    const link = event.target.closest("a");
    if (!link || !compact.matches) return;
    contents.open = false;
    // Keep keyboard reading at the chosen section after its navigation list closes.
    const heading = document.getElementById(link.hash.slice(1)).querySelector("h2");
    heading.tabIndex = -1;
    heading.focus({preventScroll: true});
  });
  compact.addEventListener("change", setContentsMode);
  window.addEventListener("scroll", scheduleUpdate, {passive: true});
  window.addEventListener("resize", scheduleUpdate);
  window.addEventListener("pageshow", scheduleUpdate);
  setContentsMode();
})();
