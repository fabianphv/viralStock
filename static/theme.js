(() => {
  let localTheme;
  try { localTheme = localStorage.getItem("viralstock-theme"); } catch {}
  const root = document.documentElement;
  const selected = localTheme || root.dataset.preference;
  if (selected === "light" || selected === "dark") root.dataset.theme = selected;
})();

