// Збирання фронтенду: bundling + мініфікація JS і CSS у каталог dist/,
// який потім копіюється в образ nginx (див. Dockerfile).
import { copyFile, mkdir, rm, stat } from "node:fs/promises";
import { build } from "esbuild";

const outdir = "dist";

await rm(outdir, { recursive: true, force: true });
await mkdir(`${outdir}/js`, { recursive: true });

await build({
  entryPoints: ["public/js/app.js"],
  bundle: true,
  minify: true,
  sourcemap: true,
  format: "esm",
  target: ["es2022"],
  outfile: `${outdir}/js/app.js`,
  logLevel: "info",
});

await build({
  entryPoints: ["public/styles.css"],
  bundle: true,
  minify: true,
  outfile: `${outdir}/styles.css`,
  logLevel: "info",
});

await copyFile("public/index.html", `${outdir}/index.html`);

for (const file of ["index.html", "styles.css", "js/app.js"]) {
  const { size } = await stat(`${outdir}/${file}`);
  console.log(`dist/${file}: ${size} B`);
}
