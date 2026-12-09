import js from "@eslint/js";
import globals from "globals";

export default [
  { ignores: ["dist/**", "node_modules/**"] },
  js.configs.recommended,
  {
    rules: {
      "no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
      "no-var": "error",
      "prefer-const": "error",
      eqeqeq: ["error", "always"],
      curly: ["error", "multi-line"],
      "no-console": "warn",
    },
  },
  {
    // Код, що виконується в браузері
    files: ["public/**/*.js"],
    languageOptions: { sourceType: "module", globals: globals.browser },
  },
  {
    // Скрипт збирання та тести виконуються в Node.js
    files: ["build.mjs", "tests/**/*.js", "eslint.config.js"],
    languageOptions: { sourceType: "module", globals: globals.node },
    rules: { "no-console": "off" },
  },
];
