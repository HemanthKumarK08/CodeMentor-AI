const puppeteer = require("puppeteer-core");
const fs = require("fs");
const path = require("path");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const PID = "2e454516-8c27-4d22-91d6-fa905872e021";

(async () => {
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });
  const page = await browser.newPage();
  const creds = fs.readFileSync(path.resolve(__dirname, "../backend/.demo_credentials.env"), "utf-8");
  const pw = creds.split("\n").find((l) => l.startsWith("DEMO_USER_PASSWORD=")).split("=")[1].trim();

  const networkLogs = [];
  page.on("request", (req) => {
    if (req.url().includes("/api/")) {
      networkLogs.push({ event: "REQ", method: req.method(), url: req.url(), postData: req.postData() });
    }
  });
  page.on("response", async (res) => {
    if (res.url().includes("/api/")) {
      let body = "";
      try {
        body = await res.text();
      } catch (e) {}
      networkLogs.push({ event: "RES", status: res.status(), url: res.url(), body: body.slice(0, 300) });
    }
  });

  const consoleErrors = [];
  page.on("console", (msg) => {
    if (msg.type() === "error" || msg.type() === "warning") {
      consoleErrors.push({ type: msg.type(), text: msg.text() });
    }
  });

  console.log("[1/4] Logging in...");
  await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
  await page.type('input[type="email"]', "hkk@gmail.com");
  await page.type('input[type="password"]', pw);
  await Promise.all([
    page.click('button[type="submit"]'),
    page.waitForNavigation({ waitUntil: "networkidle2" }),
  ]);

  console.log("[2/4] Navigating to Workspace...");
  await page.goto(`${FRONTEND_URL}/projects/${PID}`, { waitUntil: "networkidle2" });
  await new Promise((r) => setTimeout(r, 3000));

  console.log("[2.5/4] Starting fresh chat conversation...");
  const newChatBtn = await page.$('button[title="Start new conversation"]');
  if (newChatBtn) {
    await newChatBtn.click();
    await new Promise((r) => setTimeout(r, 2000));
  }

  // Target Chat textarea specifically (not Monaco Editor's ime-text-area)
  console.log('[3/4] Submitting query: "explain how the project works"...');
  const chatTextareaSelector = 'textarea[placeholder*="Ask anything"]';
  await page.waitForSelector(chatTextareaSelector, { timeout: 10000 });
  await page.click(chatTextareaSelector);
  await new Promise((r) => setTimeout(r, 200));
  await page.type(chatTextareaSelector, "explain how the project works", { delay: 10 });
  await new Promise((r) => setTimeout(r, 300));
  const startTime = Date.now();

  console.log("Pressing Enter on chat textarea to submit message...");
  await page.keyboard.press("Enter");

  // Wait for response to appear or up to 25 seconds
  console.log("[4/4] Waiting for Assistant response in Chat...");
  let finalAnswer = null;
  for (let i = 0; i < 60; i++) {
    await new Promise((r) => setTimeout(r, 1000));
    finalAnswer = await page.evaluate(() => {
      // Find the last assistant message bubble
      const bubbles = Array.from(document.querySelectorAll(".prose, div.bg-surface\\/60, .chat-message-bubble"));
      for (const b of bubbles) {
        const text = b.innerText;
        if (
          text.includes("Project Overview") ||
          text.includes("architectural tiers") ||
          text.includes("Java Project") ||
          text.includes("Car Racing Game") ||
          text.includes("execution loop") ||
          text.includes("desktop-based")
        ) {
          return text;
        }
      }
      return null;
    });

    if (finalAnswer) {
      const duration = (Date.now() - startTime) / 1000;
      console.log(`✓ Response received in ${duration.toFixed(2)}s!`);
      console.log("Response content preview:\n", finalAnswer.slice(0, 600));
      break;
    }
  }

  if (!finalAnswer) {
    console.log("No assistant response detected after 30 seconds!");
    const pageText = await page.evaluate(() => document.body.innerText);
    console.log("Page text snippet:\n", pageText.slice(0, 600));
  }

  await page.screenshot({ path: "docs/assets/acceptance/chat_remediation_success.png" });
  await page.screenshot({ path: "docs/assets/acceptance/chat_explain_project_screenshot.png" });
  console.log("Saved screenshots to docs/assets/acceptance/chat_remediation_success.png and chat_explain_project_screenshot.png");

  console.log("\n--- Network Transactions for Chat ---");
  const chatReqs = networkLogs.filter((l) => l.url.includes("/conversations") || l.url.includes("/messages"));
  console.log(JSON.stringify(chatReqs, null, 2));

  console.log("\n--- Console Errors ---");
  console.log(JSON.stringify(consoleErrors, null, 2));

  await browser.close();
})();
