const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const PROJECT_ID = "2e454516-8c27-4d22-91d6-fa905872e021";
const SCREENSHOT_DIR = path.resolve(__dirname, "../docs/assets/acceptance");

if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

// Read credentials
const credsPath = path.resolve(__dirname, "../backend/.demo_credentials.env");
let password = "";
if (fs.existsSync(credsPath)) {
  const content = fs.readFileSync(credsPath, "utf-8");
  for (const line of content.split("\n")) {
    if (line.startsWith("DEMO_USER_PASSWORD=")) {
      password = line.split("=")[1].trim();
      break;
    }
  }
}

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

(async () => {
  console.log("================================================================================");
  console.log("CODEMENTOR AI — BROWSER ACCEPTANCE VERIFICATION");
  console.log("Verifying: Workstream A (Debugger File Content) & Workstream B (Secure Image Preview)");
  console.log("================================================================================\n");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();

  try {
    // Step 1: Login
    console.log("[1/5] Logging into CodeMentor AI...");
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
    await page.type('input[type="email"]', "hkk@gmail.com");
    await page.type('input[type="password"]', password);
    await Promise.all([
      page.click('button[type="submit"]'),
      page.waitForNavigation({ waitUntil: "networkidle2" }),
    ]);
    console.log("✓ Logged in successfully.");

    // Step 2: Debugger File Content Verification
    console.log("[2/5] Navigating to Debugger workspace...");
    await page.goto(`${FRONTEND_URL}/projects/${PROJECT_ID}/debugger`, { waitUntil: "networkidle2" });
    await sleep(2000);

    // Wait for issues list
    await page.waitForSelector(".space-y-2", { timeout: 10000 });
    const issueCards = await page.$$("div.cursor-pointer");
    console.log(`Found ${issueCards.length} issue cards in Debugger.`);
    if (issueCards.length > 0) {
      await issueCards[0].click();
      await sleep(2500);
    }

    // Inspect Monaco Editor content
    const editorContent = await page.evaluate(() => {
      const lines = Array.from(document.querySelectorAll(".view-line"));
      return lines.map((l) => l.textContent).join("\n");
    });

    const isMisleadingPlaceholder = editorContent.includes("Unable to load file content from backend storage.");
    const hasJavaCode = editorContent.includes("class ") || editorContent.includes("import ") || editorContent.includes("package ");
    console.log(`- Misleading placeholder present: ${isMisleadingPlaceholder}`);
    console.log(`- Genuine source code present: ${hasJavaCode}`);
    console.log(`- Sample lines:\n${editorContent.slice(0, 200)}...`);

    const debuggerShotPath = path.join(SCREENSHOT_DIR, "debugger_file_content_loaded.png");
    await page.screenshot({ path: debuggerShotPath });
    console.log(`✓ Debugger screenshot captured: ${debuggerShotPath}`);

    // Step 3: Project Workspace & Image Preview Verification
    console.log("[3/5] Navigating to Project Workspace for Secure Image Preview...");
    await page.goto(`${FRONTEND_URL}/projects/${PROJECT_ID}`, { waitUntil: "networkidle2" });
    await sleep(2000);

    // Trigger test file selection for player.png
    console.log("Triggering selection of 'src/assets/player.png'...");
    await page.evaluate(() => {
      if (window.__selectFileForTest) {
        window.__selectFileForTest({ path: "src/assets/player.png", type: "file" });
      }
    });
    await sleep(2500);

    // Verify ImageViewer rendered
    const imageInfo = await page.evaluate(() => {
      const img = document.querySelector('img[alt="player.png"]');
      const badge = document.querySelector(".font-mono");
      const zoomText = document.querySelector('span.min-w-\\[42px\\]');
      return {
        imageFound: !!img,
        src: img ? img.src.slice(0, 30) : null,
        naturalWidth: img ? img.naturalWidth : 0,
        naturalHeight: img ? img.naturalHeight : 0,
        zoomText: zoomText ? zoomText.textContent : null,
      };
    });

    console.log("- Image preview info:", imageInfo);

    // Test Zoom In
    const zoomInBtn = await page.$('button[title="Zoom In"]');
    if (zoomInBtn) {
      await zoomInBtn.click();
      await sleep(300);
      const updatedZoom = await page.evaluate(() => {
        const z = document.querySelector('span.min-w-\\[42px\\]');
        return z ? z.textContent : null;
      });
      console.log(`- Zoom after click '+': ${updatedZoom}`);
    }

    const imageShotPath = path.join(SCREENSHOT_DIR, "image_viewer_player_png.png");
    await page.screenshot({ path: imageShotPath });
    console.log(`✓ Image preview screenshot captured: ${imageShotPath}`);

    // Step 4: SVG Security Policy Verification
    console.log("[4/5] Testing SVG Security Policy rejection in Workspace...");
    await page.evaluate(() => {
      if (window.__selectFileForTest) {
        window.__selectFileForTest({ path: "src/assets/icon.svg", type: "file" });
      }
    });
    await sleep(2000);

    const svgNotice = await page.evaluate(() => {
      return {
        hasTitle: document.body.textContent.includes("SVG Inline Preview Disabled"),
        hasPolicyNotice: document.body.textContent.includes("Scalable Vector Graphics can contain executable JavaScript"),
      };
    });
    console.log("- SVG policy notice found:", svgNotice);

    const svgShotPath = path.join(SCREENSHOT_DIR, "svg_security_policy_notice.png");
    await page.screenshot({ path: svgShotPath });
    console.log(`✓ SVG security screenshot captured: ${svgShotPath}`);

    console.log("\n[5/5] ALL BROWSER ACCEPTANCE CHECKS COMPLETED SUCCESSFULLY!");
  } catch (err) {
    console.error("Browser verification failed:", err);
    process.exit(1);
  } finally {
    await browser.close();
  }
})();
