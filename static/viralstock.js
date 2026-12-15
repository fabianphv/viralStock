const root = document.documentElement;
const colors = matchMedia("(prefers-color-scheme: dark)");

document.querySelectorAll("[data-budget-preset]").forEach((button) => {
  button.addEventListener("click", () => {
    const budget = button.form.elements.namedItem("budget");
    if (button.dataset.budgetPreset) budget.value = button.dataset.budgetPreset;
    budget.focus();
  });
});

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!form.matches("form.hero-search, form.commerce-form")) return;
  form.setAttribute("aria-busy", "true");
  form.classList.add("form-busy");
  const placeholder = document.createElement("div");
  placeholder.className = "loading-results";
  placeholder.setAttribute("role", "status");
  const label = document.createElement("span");
  label.className = "sr-only";
  label.textContent = "Cargando resultados…";
  placeholder.append(label);
  for (let i = 0; i < 3; i += 1) {
    const bar = document.createElement("span");
    bar.className = "loading-bar";
    bar.setAttribute("aria-hidden", "true");
    placeholder.append(bar);
  }
  form.after(placeholder);
});
window.addEventListener("pageshow", () => {
  document.querySelectorAll(".loading-results").forEach((item) => item.remove());
  document.querySelectorAll(".form-busy").forEach((form) => {
    form.removeAttribute("aria-busy");
    form.classList.remove("form-busy");
  });
});

document.querySelectorAll("[data-commune-for]").forEach((select) => {
  const region = select.form?.elements.namedItem(select.dataset.communeFor);
  if (!region) return;
  const groups = Array.from(select.querySelectorAll("optgroup"));
  const update = () => {
    const previous = select.value;
    groups.forEach((group) => group.remove());
    groups.filter((group) => !region.value || group.firstElementChild?.dataset.region === region.value)
      .forEach((group) => select.append(group));
    select.value = Array.from(select.options).some((option) => option.value === previous) ? previous : "";
  };
  region.addEventListener("change", update);
  update();
});

document.querySelector("[data-toggle-theme]")?.addEventListener("click", () => {
  const current = root.dataset.theme || (colors.matches ? "dark" : "light");
  root.dataset.theme = current === "dark" ? "light" : "dark";
  try { localStorage.setItem("viralstock-theme", root.dataset.theme); } catch {}
});

document.getElementById("id_theme")?.form.addEventListener("submit", () => {
  try { localStorage.removeItem("viralstock-theme"); } catch {}
});

document.querySelector("[data-region-filter]")?.addEventListener("change", (event) => {
  const form = event.target.form;
  form.elements.sector.value = "";
  form.elements.outlet.value = "";
});

const scenario = document.querySelector("[data-scenario-toggle]");
if (scenario) {
  const fields = document.querySelector("[data-scenario-fields]");
  const sync = () => {
    fields.hidden = !scenario.checked;
    fields.querySelectorAll("input").forEach((input) => { input.disabled = !scenario.checked; });
  };
  scenario.addEventListener("change", sync);
  sync();
}

const svgNS = "http://www.w3.org/2000/svg";
const currency = new Intl.NumberFormat("es-CL", {style: "currency", currency: "CLP"});
const dates = new Intl.DateTimeFormat("es-CL", {day: "numeric", month: "short", year: "numeric", timeZone: "UTC"});

function element(tag, attributes, text) {
  const node = document.createElementNS(svgNS, tag);
  Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
  if (text) node.textContent = text;
  return node;
}

document.querySelectorAll("[data-chart]").forEach((container) => {
  const data = JSON.parse(document.getElementById(container.dataset.chart).textContent);
  const metric = container.dataset.metric;
  const format = metric ? new Intl.NumberFormat("es-CL", {maximumFractionDigits: 3}) : currency;
  if (!data.length) {
    container.hidden = true;
    return;
  }
  const svg = container.querySelector("svg");
  const output = container.querySelector("output");
  const cursor = container.querySelector("input");
  const bottom = 187;
  const left = 95;
  const width = 520;
  const minimum = Math.min(...data.map((row) => row.average));
  const maximum = Math.max(...data.map((row) => row.average));
  const padding = Math.max(metric ? 1 : 20, (maximum - minimum) * .12);
  const low = Math.max(0, minimum - padding);
  const high = maximum + padding;
  const timestamps = data.map((row) => Date.parse(row.date));
  const first = timestamps[0];
  const span = timestamps.at(-1) - first;
  const x = (index) => span ? left + width * (timestamps[index] - first) / span : left + width / 2;
  const y = (value) => bottom - (value - low) / (high - low) * 158;
  const points = data.map((row, index) => [x(index), y(row.average)]);
  [0, .33, .66, 1].forEach((ratio) => {
    const value = low + (high - low) * ratio;
    const gridY = y(value);
    svg.append(element("line", {x1: left, x2: left + width, y1: gridY, y2: gridY, class: "axis"}));
    svg.append(element("text", {x: left - 10, y: gridY + 4, "text-anchor": "end"}, format.format(value)));
  });
  const line = points.map(([px, py]) => px + "," + py).join(" ");
  svg.append(element("polygon", {points: left + "," + bottom + " " + line + " " + x(data.length - 1) + "," + bottom, class: "area"}));
  svg.append(element("polyline", {points: line, class: "series"}));
  const mark = element("circle", {r: 7, class: "chart-point"});
  svg.append(mark);
  const axisDate = new Intl.DateTimeFormat("es-CL", {day: "numeric", month: "short", timeZone: "UTC"});
  svg.append(element("text", {x: x(0), y: 213, "text-anchor": span ? "start" : "middle"}, axisDate.format(first)));
  if (span) {
    svg.append(element("text", {x: x(data.length - 1), y: 213, "text-anchor": "end"}, axisDate.format(timestamps.at(-1))));
  }
  cursor.max = data.length - 1;
  cursor.value = data.length - 1;
  cursor.disabled = data.length < 2;
  function show(index) {
    const row = data[index];
    mark.setAttribute("cx", points[index][0]);
    mark.setAttribute("cy", points[index][1]);
    const date = dates.format(new Date(row.date));
    output.textContent = metric
      ? date + " · " + format.format(row.average) + " · " + metric
      : date + " · Prom. " + currency.format(row.average)
        + " · Mín. " + currency.format(row.minimum) + " · Máx. " + currency.format(row.maximum);
    cursor.setAttribute("aria-valuetext", output.textContent);
  }
  cursor.addEventListener("input", () => show(Number(cursor.value)));
  svg.addEventListener("pointerdown", (event) => {
    const matrix = svg.getScreenCTM();
    if (!matrix) return;
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    const closest = points.reduce((best, [px], index) => (
      Math.abs(px - point.x) < Math.abs(points[best][0] - point.x) ? index : best
    ), 0);
    cursor.value = closest;
    show(Number(cursor.value));
  });
  container.querySelector(".chart-actions").hidden = false;
  show(data.length - 1);
});

