import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL || "http://127.0.0.1:5173";

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();

  await page.goto(BASE_URL);
  await page.waitForSelector("text=Deine Fahrt", { timeout: 10000 });

  const tripButton = await page.locator("button:has-text('Frankfurt → München')").first();
  await tripButton.waitFor({ state: "visible", timeout: 10000 });
  await tripButton.click();

  await page.waitForSelector("text=Mögliche Begegnungen", { timeout: 10000 });
  await page.waitForSelector("text=Stuttgart fans", { timeout: 10000 });
  await page.waitForSelector("text=Dortmund fans", { timeout: 10000 });

  await page.screenshot({ path: "/tmp/fanroute_smoke.png", fullPage: true });

  console.log("Smoke test passed!");
  await browser.close();
})();
