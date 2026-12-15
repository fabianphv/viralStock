fetch("/pwa/datos-publicos.json", {credentials: "omit"}).then((response) => {
  if (!response.ok) throw new Error("Resumen público no disponible");
  return response.json();
}).then((summary) => {
  for (const field of document.querySelectorAll("[data-key]")) {
    field.textContent = summary[field.dataset.key] ?? "Sin dato";
  }
  document.querySelector("[data-summary]").hidden = false;
}).catch(() => {});

