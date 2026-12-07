(() => {
  const nav = document.querySelector(".page-links");
  const links = Array.from(nav.querySelectorAll("a"));

  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey ||
        event.metaKey || event.isComposing || event.target.isContentEditable ||
        event.target.closest?.("input, textarea, select, [role=textbox], video, audio")) return;
    if (event.key.toLowerCase() === "m") {
      event.preventDefault();
      (nav.querySelector("[aria-current]") || links[0]).focus();
    }
  });

  nav.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey ||
        event.metaKey || event.isComposing) return;
    const key = event.key;
    const destination = links.find(link => link.getAttribute("aria-keyshortcuts") === key.toUpperCase());
    if (destination) {
      event.preventDefault();
      destination.click();
      return;
    }
    const offsets = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -1, ArrowDown: 1 };
    if (key in offsets) {
      event.preventDefault();
      const index = links.indexOf(document.activeElement);
      links[(index + offsets[key] + links.length) % links.length].focus();
    }
  });
})();
