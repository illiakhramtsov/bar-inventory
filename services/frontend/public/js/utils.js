// Чисті функції інтерфейсу: без DOM і мережі, тому їх легко тестувати в Node.js.

export const NUMERIC_ITEM_FIELDS = ["volume_ml", "full_weight_g", "empty_weight_g", "min_stock_ml"];

export function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return Number(value).toLocaleString("uk-UA");
}

export function isBelowMin(item) {
  return item.remaining_ml !== null && item.remaining_ml !== undefined && item.remaining_ml < item.min_stock_ml;
}

export function fillBarWidth(fillPercent) {
  if (fillPercent === null || fillPercent === undefined) {
    return 0;
  }
  return Math.max(0, Math.min(100, Number(fillPercent)));
}

/** Перетворює дані форми на тіло запиту POST /api/items і перевіряє їх. */
export function parseItemForm(formData) {
  const payload = {
    name: String(formData.name ?? "").trim(),
    category: String(formData.category ?? "").trim() || "other",
  };
  for (const key of NUMERIC_ITEM_FIELDS) {
    payload[key] = Number(formData[key]);
  }
  const errors = [];
  if (!payload.name) errors.push("Вкажіть назву");
  for (const key of ["volume_ml", "full_weight_g", "empty_weight_g"]) {
    if (!Number.isFinite(payload[key]) || payload[key] <= 0) errors.push(`Поле ${key} має бути більше 0`);
  }
  if (!Number.isFinite(payload.min_stock_ml) || payload.min_stock_ml < 0) {
    errors.push("Мінімальний запас не може бути від'ємним");
  }
  if (payload.full_weight_g <= payload.empty_weight_g) {
    errors.push("Вага повної пляшки має бути більшою за вагу порожньої");
  }
  return { payload, errors };
}

/** Витягує зрозуміле повідомлення з тіла відповіді FastAPI з помилкою. */
export function apiErrorDetail(status, body, fallback = "") {
  if (body && typeof body.detail === "string") return `${status}: ${body.detail}`;
  if (body && Array.isArray(body.detail)) {
    const messages = body.detail.map((d) => d.msg ?? JSON.stringify(d));
    return `${status}: ${messages.join("; ")}`;
  }
  return `${status}: ${fallback}`.trim();
}
