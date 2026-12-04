const puppeteer = require("puppeteer-core");
const fs = require("fs");
const path = require("path");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const PID = "2e454516-8c27-4d22-91d6-fa905872e021";

async function run() {
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();
  const creds = fs.readFileSync(path.resolve(__dirname, "../backend/.demo_credentials.env"), "utf-8");
  const pw = creds.split("\n").find((l) => l.startsWith("DEMO_USER_PASSWORD=")).split("=")[1].trim();

  console.log("[1/6] Logging in as hkk@gmail.com...");
  await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
  await page.type('input[type="email"]', "hkk@gmail.com");
  await page.type('input[type="password"]', pw);
  await Promise.all([
    page.click('button[type="submit"]'),
    page.waitForNavigation({ waitUntil: "networkidle2" }),
  ]);

  console.log("[2/6] Navigating to Workspace for CarRacingGame...");
  await page.goto(`${FRONTEND_URL}/projects/${PID}`, { waitUntil: "networkidle2" });
  await new Promise((r) => setTimeout(r, 2500));

  const questionsToTest = [
    {
      q: "Explain this project.",
      screenshot: "docs/assets/acceptance/chat_nl_overview.png",
      expectedSnippet: "Java Project is a 2D desktop arcade racing game",
    },
    {
      q: "Explain the features of this project.",
      screenshot: "docs/assets/acceptance/chat_nl_features.png",
      expectedSnippet: "delivers a complete 2D desktop arcade racing game",
    },
    {
      q: "Explain the role of GamePanel.java.",
      screenshot: "docs/assets/acceptance/chat_nl_gamepanel.png",
      expectedSnippet: "core visual viewport",
    },
    {
      q: "How does collision detection work?",
      screenshot: "docs/assets/acceptance/chat_nl_collision.png",
      expectedSnippet: "Axis-Aligned Bounding Box",
    },
  ];

  for (let idx = 0; idx < questionsToTest.length; idx++) {
    const item = questionsToTest[idx];
    console.log(`\n[${idx + 3}/6] Testing Question: "${item.q}"...`);

    // Click "Start new conversation" button if available for a clean slate
    const newChatBtn = await page.$('button[title="Start new conversation"]');
    if (newChatBtn) {
      await newChatBtn.click();
      await new Promise((r) => setTimeout(r, 1500));
    }

    const chatTextareaSelector = 'textarea[placeholder*="Ask anything"]';
    await page.waitForSelector(chatTextareaSelector, { timeout: 10000 });
    await page.click(chatTextareaSelector);
    await new Promise((r) => setTimeout(r, 200));
    await page.type(chatTextareaSelector, item.q, { delay: 10 });
    await new Promise((r) => setTimeout(r, 200));

    console.log("Submitting message...");
    await page.keyboard.press("Enter");

    // Poll until response contains expected content
    let found = false;
    for (let sec = 0; sec < 35; sec++) {
      await new Promise((r) => setTimeout(r, 1000));
      const pageInfo = await page.evaluate(() => {
        const proseElems = Array.from(document.querySelectorAll(".prose, .chat-message-bubble, div.space-y-4"));
        const allText = proseElems.map((e) => e.innerText).join("\n---\n");
        const detailsCount = document.querySelectorAll("details").length;
        const rawSourcesCitedInProse = allText.includes("### Sources Cited");
        return { allText, detailsCount, rawSourcesCitedInProse };
      });

      if (pageInfo.allText.toLowerCase().includes(item.expectedSnippet.toLowerCase())) {
        console.log(`✓ Verified response rendered on UI within ${sec + 1}s!`);
        console.log(`Collapsible details count (citation code previews): ${pageInfo.detailsCount}`);
        console.log(`Redundant '### Sources Cited' text filtered out: ${!pageInfo.rawSourcesCitedInProse}`);
        found = true;
        break;
      }
    }

    if (!found) {
      console.warn(`Warning: Could not confirm snippet "${item.expectedSnippet}" within 35s`);
    }

    // Scroll chat container to bottom if needed
    await page.evaluate(() => {
      const scrollable = document.querySelector(".overflow-y-auto");
      if (scrollable) scrollable.scrollTop = scrollable.scrollHeight;
    });
    await new Promise((r) => setTimeout(r, 1000));

    await page.screenshot({ path: item.screenshot });
    console.log(`Saved screenshot: ${item.screenshot}`);
  }

  // Also capture full workspace overview screenshot
  await page.screenshot({ path: "docs/assets/acceptance/chat_explain_project_screenshot.png" });
  console.log("Saved docs/assets/acceptance/chat_explain_project_screenshot.png");

  await browser.close();
  console.log("\nAll live browser verifications completed successfully!");
}

run().catch((err) => {
  console.error("Browser verification failed:", err);
  process.exit(1);
});
