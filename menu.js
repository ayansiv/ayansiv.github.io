(() => {
  const menu = document.getElementById("site-menu");
  const trigger = document.querySelector(".menu-toggle");
  if (typeof menu.showModal !== "function") return;

  // The open, inline navigation also works when JavaScript is unavailable.
  menu.close();
  trigger.hidden = false;
  trigger.addEventListener("click", () => menu.showModal());
  menu.querySelector(".menu-close").addEventListener("click", () => menu.close());
  menu.addEventListener("click", event => {
    if (event.target === menu && event.clientY >= menu.getBoundingClientRect().bottom) {
      menu.close();
    }
  });

  document.addEventListener("keydown", event => {
    if (event.key.toLowerCase() !== "m" || event.repeat || event.defaultPrevented ||
        event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
    const target = event.target;
    if (target instanceof Element && (target.isContentEditable ||
        target.closest("input, textarea, select, [role=textbox]"))) return;

    event.preventDefault();
    if (menu.open) menu.close();
    else menu.showModal();
  });
})();
