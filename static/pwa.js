(() => {
  const install = document.querySelector("[data-pwa-install]");
  let prompt;

  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/service-worker.js").then(() => navigator.serviceWorker.ready)
      .then(() => {
        const warmPublicData = () => fetch("/pwa/datos-publicos.json", {credentials: "omit"}).catch(() => {});
        if (navigator.serviceWorker.controller) return warmPublicData();
        navigator.serviceWorker.addEventListener("controllerchange", warmPublicData, {once: true});
      })
      .catch(() => {});
  }
  window.addEventListener("beforeinstallprompt", (event) => {
    if (!install) return;
    event.preventDefault();
    prompt = event;
    install.hidden = false;
  });
  install?.addEventListener("click", async () => {
    if (!prompt) return;
    const installPrompt = prompt;
    prompt = undefined;
    install.hidden = true;
    await installPrompt.prompt();
  });
  window.addEventListener("appinstalled", () => {
    if (install) install.hidden = true;
  });
})();

