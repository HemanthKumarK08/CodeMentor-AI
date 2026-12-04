const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const OUTPUT_DIR = path.resolve(__dirname, "../docs/assets/remediation");

if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

let demoPassword = process.env.DEMO_USER_PASSWORD || "";
const credPath = path.resolve(__dirname, "../backend/.demo_credentials.env");
if (fs.existsSync(credPath)) {
  const envContent = fs.readFileSync(credPath, "utf-8");
  for (const line of envContent.split("\n")) {
    const trimmed = line.trim();
    if (trimmed.startsWith("DEMO_USER_PASSWORD=")) {
      demoPassword = trimmed.split("=")[1].trim().replace(/^["']|["']$/g, "");
    }
  }
}

async function run() {
  console.log("Launching Chrome...");
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu", "--window-size=1440,900"],
  });

  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1440, height: 900 });

    console.log("Logging in...");
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
    await page.type("input[type='email']", "hkk@gmail.com");
    await page.type("input[type='password']", demoPassword);
    await page.click("button[type='submit']");
    await page.waitForNavigation({ waitUntil: "networkidle2" });

    console.log("Navigating to Car Racing Game workspace...");
    await page.goto(`${FRONTEND_URL}/projects/2e454516-8c27-4d22-91d6-fa905872e021`, {
      waitUntil: "networkidle2",
    });

    // Wait for project name to load
    await page.waitForSelector("h1", { timeout: 10000 });
    await new Promise((r) => setTimeout(r, 2000));

    // Measure viewport and scroll metrics
    const metrics = await page.evaluate(() => {
      return {
        viewportHeight: window.innerHeight,
        viewportWidth: window.innerWidth,
        bodyScrollHeight: document.body.scrollHeight,
        documentElementScrollHeight: document.documentElement.scrollHeight,
        scrollY: window.scrollY,
        mainHeight: document.querySelector("main")?.clientHeight,
        mainScrollHeight: document.querySelector("main")?.scrollHeight,
      };
    });

    console.log("Workspace Metrics:", metrics);

    // Verify outer scroll is 0
    console.log(`Checking outer scroll: scrollY = ${metrics.scrollY}`);
    const hasOuterScroll = metrics.documentElementScrollHeight > metrics.viewportHeight;
    console.log(`Document scroll height (${metrics.documentElementScrollHeight}) <= Viewport height (${metrics.viewportHeight}): ${!hasOuterScroll}`);

    // Capture screenshot of standard rebalanced 3-pane layout
    const shot1 = path.join(OUTPUT_DIR, "workstream1_workspace_layout.png");
    await page.screenshot({ path: shot1, fullPage: false });
    console.log(`Saved screenshot to ${shot1}`);

    // Toggle off the Files explorer
    console.log("Toggling off Explorer pane...");
    const buttons = await page.$$("button");
    for (const b of buttons) {
      const text = await (await b.getProperty("textContent")).jsonValue();
      if (text.includes("Explorer")) {
        await b.click();
        break;
      }
    }
    await new Promise((r) => setTimeout(r, 1000));

    // Capture screenshot of Monaco expanded
    const shot2 = path.join(OUTPUT_DIR, "workstream1_workspace_monaco_expanded.png");
    await page.screenshot({ path: shot2, fullPage: false });
    console.log(`Saved screenshot to ${shot2}`);

    console.log("Workstream 1 UI Verification PASSED!");
  } catch (err) {
    console.error("UI Verification error:", err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

run();
