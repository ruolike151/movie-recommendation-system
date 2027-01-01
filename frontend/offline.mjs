import { build } from "vite";
import { writeFile } from "node:fs/promises";
const { output } = await build({
  mode: "demo",
  build: {
    write: false,
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
});
const css = output.find((x) => x.fileName.endsWith(".css")).source;
const js = output
  .find((x) => x.type === "chunk")
  .code.replaceAll("</script", "<\\/script");
await writeFile(
  "dist-demo.html",
  '<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>映屿 · 示例模式</title><style>' +
    css +
    '</style><div id="app"></div><script type="module">' +
    js +
    "</script></html>",
);
