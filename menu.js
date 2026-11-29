(() => {
  const menu = document.getElementById("site-menu");
  const trigger = document.querySelector(".menu-toggle");
  if (typeof menu.showModal !== "function") return;

  // The open, inline navigation also works when JavaScript is unavailable.
  menu.close();
  const pages = Array.from(menu.querySelectorAll(".menu-pages a"));
  const currentPage = pages.find(page => page.hasAttribute("aria-current")) || pages[0];
  currentPage.autofocus = true;
  trigger.hidden = false;
  trigger.addEventListener("click", () => menu.showModal());
  menu.querySelector(".menu-close").addEventListener("click", () => menu.close());
  menu.addEventListener("click", event => {
    if (event.target === menu && event.clientY >= menu.getBoundingClientRect().bottom) {
      menu.close();
    }
  });

  document.addEventListener("keydown", event => {
    if (event.repeat || event.defaultPrevented ||
        event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
    const target = event.target;
    if (target instanceof Element && (target.isContentEditable ||
        target.closest("input, textarea, select, [role=textbox]"))) return;

    const key = event.key.toUpperCase();
    if (key === "M") {
      event.preventDefault();
      if (menu.open) menu.close();
      else menu.showModal();
      return;
    }
    if (!menu.open) return;

    const destination = pages.find(page => page.getAttribute("aria-keyshortcuts") === key);
    if (destination) {
      event.preventDefault();
      destination.click();
      return;
    }

    const backward = event.key === "ArrowUp" || event.key === "ArrowLeft";
    if (!backward && event.key !== "ArrowDown" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const index = pages.indexOf(document.activeElement);
    const next = backward ? pages[index - 1] || pages[pages.length - 1] : pages[index + 1] || pages[0];
    next.focus();
  });
})();
