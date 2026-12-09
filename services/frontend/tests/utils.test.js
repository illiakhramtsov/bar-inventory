// Юніт-тести чистих функцій інтерфейсу (вбудований раннер node:test).
import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  apiErrorDetail,
  escapeHtml,
  fillBarWidth,
  formatNumber,
  isBelowMin,
  parseItemForm,
} from "../public/js/utils.js";

describe("escapeHtml", () => {
  it("екранує спецсимволи HTML", () => {
    assert.equal(escapeHtml(`<img src=x onerror="a('b')">&`), "&lt;img src=x onerror=&quot;a(&#39;b&#39;)&quot;&gt;&amp;");
  });

  it("перетворює не-рядки на рядок", () => {
    assert.equal(escapeHtml(42), "42");
  });
});

describe("formatNumber", () => {
  it("повертає тире для відсутнього значення", () => {
    assert.equal(formatNumber(null), "—");
    assert.equal(formatNumber(undefined), "—");
    assert.equal(formatNumber("abc"), "—");
  });

  it("форматує число за українською локаллю", () => {
    assert.equal(formatNumber(1000).replace(/\s/g, " "), "1 000");
    assert.equal(formatNumber(254.5), "254,5");
  });
});

describe("isBelowMin", () => {
  it("true, якщо залишок менший за мінімум", () => {
    assert.equal(isBelowMin({ remaining_ml: 100, min_stock_ml: 300 }), true);
  });

  it("false, якщо залишок дорівнює мінімуму або більший", () => {
    assert.equal(isBelowMin({ remaining_ml: 300, min_stock_ml: 300 }), false);
    assert.equal(isBelowMin({ remaining_ml: 500, min_stock_ml: 300 }), false);
  });

  it("false для незваженої позиції", () => {
    assert.equal(isBelowMin({ remaining_ml: null, min_stock_ml: 300 }), false);
  });
});

describe("fillBarWidth", () => {
  it("обмежує значення діапазоном 0..100", () => {
    assert.equal(fillBarWidth(null), 0);
    assert.equal(fillBarWidth(-5), 0);
    assert.equal(fillBarWidth(36.4), 36.4);
    assert.equal(fillBarWidth(150), 100);
  });
});

describe("parseItemForm", () => {
  const valid = {
    name: "  Aperol 1.0 ",
    category: "",
    volume_ml: "1000",
    full_weight_g: "1650",
    empty_weight_g: "600",
    min_stock_ml: "500",
  };

  it("перетворює рядки форми на числа та обрізає пробіли", () => {
    const { payload, errors } = parseItemForm(valid);
    assert.deepEqual(errors, []);
    assert.deepEqual(payload, {
      name: "Aperol 1.0",
      category: "other",
      volume_ml: 1000,
      full_weight_g: 1650,
      empty_weight_g: 600,
      min_stock_ml: 500,
    });
  });

  it("повертає помилки для некоректних даних", () => {
    const { errors } = parseItemForm({ ...valid, name: " ", volume_ml: "0", full_weight_g: "500", min_stock_ml: "-1" });
    assert.equal(errors.length, 4);
    assert.ok(errors.includes("Вкажіть назву"));
    assert.ok(errors.includes("Вага повної пляшки має бути більшою за вагу порожньої"));
  });
});

describe("apiErrorDetail", () => {
  it("рядковий detail", () => {
    assert.equal(apiErrorDetail(404, { detail: "Item 9 not found" }), "404: Item 9 not found");
  });

  it("detail-список помилок валідації FastAPI", () => {
    const body = { detail: [{ msg: "Field required" }, { msg: "Input should be greater than 0" }] };
    assert.equal(apiErrorDetail(422, body), "422: Field required; Input should be greater than 0");
  });

  it("запасний текст, якщо тіла немає", () => {
    assert.equal(apiErrorDetail(502, null, "Bad Gateway"), "502: Bad Gateway");
  });
});
