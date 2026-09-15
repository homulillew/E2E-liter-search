// Render a batch to self-contained SVG. No browser, network or model is used.
"use strict";
const { mathjax } = require("mathjax-full/js/mathjax.js");
const { TeX } = require("mathjax-full/js/input/tex.js");
const { SVG } = require("mathjax-full/js/output/svg.js");
const { liteAdaptor } = require("mathjax-full/js/adaptors/liteAdaptor.js");
const { RegisterHTMLHandler } = require("mathjax-full/js/handlers/html.js");
const { AllPackages } = require("mathjax-full/js/input/tex/AllPackages.js");
const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const doc = mathjax.document("", {
  InputJax: new TeX({ packages: AllPackages }),
  OutputJax: new SVG({ fontCache: "none" }),
});
let input = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", chunk => { input += chunk; });
process.stdin.on("end", () => {
  try {
    const expressions = JSON.parse(input);
    if (!Array.isArray(expressions)) throw new Error("Expected a math batch");
    const output = expressions.map(({ expression, display }) => {
      if (typeof expression !== "string" || typeof display !== "boolean") {
        throw new Error("Invalid math entry");
      }
      const node = doc.convert(expression, { display });
      const svg = adaptor.innerHTML(node);
      if (/data-mjx-error=/.test(svg)) throw new Error("MathJax rejected an expression");
      return svg;
    });
    process.stdout.write(JSON.stringify(output));
  } catch (error) {
    process.stderr.write(`HTML math rendering failed: ${error.message}\n`);
    process.exitCode = 2;
  }
});
