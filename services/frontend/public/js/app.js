import { apiErrorDetail, escapeHtml, fillBarWidth, formatNumber, isBelowMin, parseItemForm } from "./utils.js";

const message = document.getElementById("message");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.style.color = isError ? "#b5402a" : "#6b645c";
}

async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let body = null;
    try {
      body = await response.json();
    } catch {
      /* тіло відповіді не JSON */
    }
    throw new Error(apiErrorDetail(response.status, body, response.statusText));
  }
  return response.status === 204 ? null : response.json();
}

function renderItems(items) {
  const body = document.getElementById("items-body");
  if (items.length === 0) {
    body.innerHTML = '<tr><td colspan="9">Позицій ще немає — додайте першу у формі нижче.</td></tr>';
    return;
  }
  body.innerHTML = items
    .map((item) => {
      const low = isBelowMin(item);
      const fill = fillBarWidth(item.fill_percent);
      const fillCell = item.fill_percent === null
        ? "не зважено"
        : `<span class="bar"><span style="width:${fill}%"></span></span>${fill}%`;
      return `
        <tr class="${low ? "low" : ""}">
          <td>${item.id}</td>
          <td>${escapeHtml(item.name)}</td>
          <td>${escapeHtml(item.category)}</td>
          <td>${formatNumber(item.volume_ml)}</td>
          <td>${formatNumber(item.min_stock_ml)}</td>
          <td>${formatNumber(item.remaining_ml)}</td>
          <td>${fillCell}</td>
          <td>
            <input type="number" min="1" step="any" id="weight-${item.id}" placeholder="${item.empty_weight_g}–${item.full_weight_g}">
            <button class="secondary" data-action="weigh" data-id="${item.id}">OK</button>
          </td>
          <td><button class="danger" data-action="delete" data-id="${item.id}">✕</button></td>
        </tr>`;
    })
    .join("");
}

function renderShortages(result) {
  document.getElementById("cache-flag").textContent = result.cached ? "(з кешу Redis)" : "(свіжий розрахунок)";
  const body = document.getElementById("shortages-body");
  if (result.data.length === 0) {
    body.innerHTML = '<tr><td colspan="5">Дефіциту немає</td></tr>';
    return;
  }
  body.innerHTML = result.data
    .map((row) => `
      <tr>
        <td>${escapeHtml(row.name)}</td>
        <td>${formatNumber(row.remaining_ml)}</td>
        <td>${formatNumber(row.min_stock_ml)}</td>
        <td>${formatNumber(row.deficit_ml)}</td>
        <td>${row.bottles_to_order}</td>
      </tr>`)
    .join("");
}

function renderSummary(result) {
  const data = result.data;
  document.getElementById("s-total").textContent = data.total_items;
  document.getElementById("s-below").textContent = data.items_below_min;
  document.getElementById("s-remaining").textContent = formatNumber(data.total_remaining_ml);
  document.getElementById("s-fill").textContent =
    data.average_fill_percent === null ? "—" : `${data.average_fill_percent}%`;
}

async function loadItems() {
  renderItems(await request("/api/items"));
}

async function loadAnalytics({ clearCache = false } = {}) {
  if (clearCache) {
    await request("/api/analytics/cache/clear", { method: "POST" });
  }
  const [shortages, summary] = await Promise.all([
    request("/api/analytics/shortages"),
    request("/api/analytics/summary"),
  ]);
  renderShortages(shortages);
  renderSummary(summary);
}

async function reloadAll({ clearCache = false } = {}) {
  try {
    await loadItems();
    await loadAnalytics({ clearCache });
  } catch (error) {
    showMessage(`Помилка завантаження: ${error.message}`, true);
  }
}

document.getElementById("item-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const { payload, errors } = parseItemForm(Object.fromEntries(new FormData(form).entries()));
  if (errors.length > 0) {
    showMessage(errors.join(". "), true);
    return;
  }
  try {
    const created = await request("/api/items", { method: "POST", body: JSON.stringify(payload) });
    showMessage(`Додано позицію «${created.name}»`);
    form.reset();
    await reloadAll({ clearCache: true });
  } catch (error) {
    showMessage(`Не вдалося додати: ${error.message}`, true);
  }
});

document.getElementById("items-body").addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const id = button.dataset.id;
  try {
    if (button.dataset.action === "weigh") {
      const input = document.getElementById(`weight-${id}`);
      const weight = Number(input.value);
      if (!weight || weight <= 0) {
        showMessage("Введіть вагу пляшки в грамах", true);
        return;
      }
      const weighing = await request(`/api/items/${id}/weighings`, {
        method: "POST",
        body: JSON.stringify({ weight_g: weight }),
      });
      showMessage(`Зважування збережено: залишок ${formatNumber(weighing.remaining_ml)} мл`);
    } else if (button.dataset.action === "delete") {
      await request(`/api/items/${id}`, { method: "DELETE" });
      showMessage(`Позицію #${id} видалено`);
    }
    await reloadAll({ clearCache: true });
  } catch (error) {
    showMessage(`Помилка: ${error.message}`, true);
  }
});

document.getElementById("refresh-analytics").addEventListener("click", () => {
  loadAnalytics().catch((error) => showMessage(`Помилка аналітики: ${error.message}`, true));
});

reloadAll();
