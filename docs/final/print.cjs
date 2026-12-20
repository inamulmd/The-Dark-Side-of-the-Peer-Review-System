// Run with Node after installing the frontend dependencies and Playwright Chromium.
const { chromium } = require("../../frontend/node_modules/playwright");
const fs = require("node:fs/promises");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

(async () => {
  const out = path.resolve(__dirname, "../../.local/Phase12");
  await fs.mkdir(out, { recursive: true });
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.emulateMedia({ media: "print" });
    for (const name of ["Report","Paper"]) {
      await page.goto(pathToFileURL(path.join(__dirname, name + ".html")).href);
      const space = await page.evaluate(async () => {
        await document.fonts.ready;
        return [...document.querySelectorAll("section")].map(s => {
          const body = s.querySelector("main");
          const bounds = body.getBoundingClientRect();
          return Math.floor(Math.min(s.querySelector("footer").getBoundingClientRect().top - bounds.bottom,
            body.scrollWidth > body.clientWidth + 1 ? -1 : Infinity));
        });
      });
      console.log(name, "clearance in pixels", space.join(" "));
      if (space.some(x => x < 8)) throw new Error("Check page overflow before printing " + name);
      await page.pdf({path: path.join(out, name + ".pdf"), preferCSSPageSize: true, printBackground: true});
    }
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
