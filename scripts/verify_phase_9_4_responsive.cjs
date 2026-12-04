/**
 * CodeMentor AI — Phase 9.4 Responsive Viewport & UI Quality Verification
 * Captures empirical screenshots across standard responsive viewports:
 * - Desktop: 1440 x 900
 * - Laptop:  1280 x 800
 * - Tablet:   768 x 1024
 * - Mobile:   390 x 844
 */
const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const OUTPUT_DIR = path.resolve(__dirname, "../docs/assets/phase_9_4");

if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

const VIEWPORTS = [
  { name: "desktop_1440x900", width: 1440, height: 900, label: "Desktop (1440x900)" },
  { name: "laptop_1280x800", width: 1280, height: 800, label: "Laptop (1280x800)" },
  { name: "tablet_768x1024", width: 768, height: 1024, label: "Tablet (768x1024)" },
  { name: "mobile_390x844", width: 390, height: 844, label: "Mobile iPhone 14 (390x844)" },
];

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

(async () => {
  console.log("================================================================================");
  console.log("PHASE 9.4: RESPONSIVE DESIGN & UI/UX VERIFICATION");
  console.log("================================================================================\n");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
  });

  const page = await browser.newPage();

  // Log in as existing user
  console.log("1. Logging in with existing verified user...");
  let demoPassword = process.env.DEMO_USER_PASSWORD || "";
  const credPath = path.resolve(__dirname, "../backend/.demo_credentials.env");
  if (fs.existsSync(credPath)) {
    const lines = fs.readFileSync(credPath, "utf8").split("\n");
    for (const line of lines) {
      if (line.startsWith("DEMO_USER_PASSWORD=")) {
        demoPassword = line.split("=")[1].trim();
      }
    }
  }

  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle0" });
  await page.type('input[type="email"]', "hkk@gmail.com");
  await page.type('input[type="password"]', demoPassword);
  await page.click('button[type="submit"]');
  await page.waitForNavigation({ waitUntil: "networkidle0" });
  console.log("   Logged in successfully. Current URL:", page.url());

  // 2. Iterate through viewports on Dashboard
  for (const vp of VIEWPORTS) {
    console.log(`\nTesting Dashboard on ${vp.label}...`);
    await page.setViewport({ width: vp.width, height: vp.height });
    await page.goto(`${FRONTEND_URL}/dashboard`, { waitUntil: "networkidle0" });
    await sleep(500);
    const ssPath = path.join(OUTPUT_DIR, `dashboard_${vp.name}.png`);
    await page.screenshot({ path: ssPath, fullPage: false });
    console.log(`   Saved: ${ssPath}`);
  }

  // 3. Test TopBar Dropdown on Desktop
  console.log("\nTesting TopBar Project Switcher Dropdown...");
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(`${FRONTEND_URL}/dashboard`, { waitUntil: "networkidle0" });
  await sleep(500);

  // Click dropdown button
  const dropdownBtn = await page.$('button[aria-haspopup="listbox"]');
  if (dropdownBtn) {
    await dropdownBtn.click();
    await sleep(400);
    const dropdownSS = path.join(OUTPUT_DIR, "topbar_project_switcher_open.png");
    await page.screenshot({ path: dropdownSS });
    console.log(`   Saved: ${dropdownSS}`);
  } else {
    console.log("   Warning: Dropdown button not found in DOM");
  }

  // 4. Test Workspace on Desktop & Mobile
  const targetProjectId = "2e454516-8c27-4d22-91d6-fa905872e021";
  console.log(`\nTesting Project Workspace (${targetProjectId})...`);
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(`${FRONTEND_URL}/projects/${targetProjectId}`, { waitUntil: "networkidle0" });
  await sleep(800);
  await page.screenshot({ path: path.join(OUTPUT_DIR, "workspace_desktop_1440x900.png") });
  console.log(`   Saved: workspace_desktop_1440x900.png`);

  // Mobile Workspace
  await page.setViewport({ width: 390, height: 844 });
  await page.goto(`${FRONTEND_URL}/projects/${targetProjectId}`, { waitUntil: "networkidle0" });
  await sleep(800);
  await page.screenshot({ path: path.join(OUTPUT_DIR, "workspace_mobile_390x844.png") });
  console.log(`   Saved: workspace_mobile_390x844.png`);

  // Architecture Visualizer on Desktop
  console.log(`\nTesting Architecture Visualizer...`);
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(`${FRONTEND_URL}/projects/${targetProjectId}/architecture`, { waitUntil: "networkidle0" });
  await sleep(1000);
  await page.screenshot({ path: path.join(OUTPUT_DIR, "architecture_desktop_1440x900.png") });
  console.log(`   Saved: architecture_desktop_1440x900.png`);

  // AI Debugger on Desktop
  console.log(`\nTesting AI Debugger...`);
  await page.goto(`${FRONTEND_URL}/projects/${targetProjectId}/debugger`, { waitUntil: "networkidle0" });
  await sleep(800);
  await page.screenshot({ path: path.join(OUTPUT_DIR, "debugger_desktop_1440x900.png") });
  console.log(`   Saved: debugger_desktop_1440x900.png`);

  // Documentation Generator on Desktop
  console.log(`\nTesting Documentation Generator...`);
  await page.goto(`${FRONTEND_URL}/projects/${targetProjectId}/documentation`, { waitUntil: "networkidle0" });
  await sleep(800);
  await page.screenshot({ path: path.join(OUTPUT_DIR, "documentation_desktop_1440x900.png") });
  console.log(`   Saved: documentation_desktop_1440x900.png`);

  // Test Generator on Desktop
  console.log(`\nTesting Test Generator...`);
  await page.goto(`${FRONTEND_URL}/projects/${targetProjectId}/test-generation`, { waitUntil: "networkidle0" });
  await sleep(800);
  await page.screenshot({ path: path.join(OUTPUT_DIR, "test_generation_desktop_1440x900.png") });
  console.log(`   Saved: test_generation_desktop_1440x900.png`);

  await browser.close();
  console.log("\n================================================================================");
  console.log("PHASE 9.4 RESPONSIVE VERIFICATION & SCREENSHOT CAPTURE COMPLETE");
  console.log("================================================================================");
})();
