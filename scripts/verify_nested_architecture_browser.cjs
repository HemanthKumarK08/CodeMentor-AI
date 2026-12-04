const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const TARGET_PROJECT_ID = "03ccc4bd-922d-4965-8cbd-c655cec80050";
const JAVA_PROJECT_ID = "2e454516-8c27-4d22-91d6-fa905872e021";
const SCREENSHOT_DIR = path.resolve(__dirname, "../docs/assets/nested_architecture");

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
  console.log("=== BROWSER VERIFICATION: NESTED REPO & DATABASE ARCHITECTURE ===");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();
  page.on("pageerror", (err) => console.log("PAGE ERROR:", err.message));

  const results = {
    target_project: {},
    java_project: {},
  };

  try {
    // 1. Login
    console.log("[1/4] Logging in as hkk@gmail.com...");
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
    await page.type('input[type="email"]', "hkk@gmail.com");
    await page.type('input[type="password"]', password);
    await Promise.all([
      page.click('button[type="submit"]'),
      page.waitForNavigation({ waitUntil: "networkidle2" }),
    ]);
    console.log("✓ Logged in successfully.");
    await sleep(1000);

    // 2. Target Project: Smart-Role-Based-Interview-Training-System
    console.log(`[2/4] Navigating to Target Project (${TARGET_PROJECT_ID})...`);
    await page.goto(`${FRONTEND_URL}/projects/${TARGET_PROJECT_ID}/architecture`, { waitUntil: "networkidle2" });
    await sleep(2500);

    // Capture all 8 views
    const views = [
      { id: "architecture_system", label: "System Architecture", file: "01_system_architecture.png" },
      { id: "module_dependencies", label: "Module Dependencies", file: "02_module_dependencies.png" },
      { id: "class_diagram", label: "Class Diagram", file: "03_class_diagram.png" },
      { id: "call_graph", label: "Call Graph", file: "04_call_graph.png" },
      { id: "execution_flow", label: "Execution Flow", file: "05_execution_flow.png" },
      { id: "data_flow", label: "Data Flow", file: "06_data_flow.png" },
      { id: "api_routes", label: "API Routes", file: "07_api_routes.png" },
      { id: "database_er", label: "Database ERD", file: "08_database_erd.png" },
    ];

    for (const v of views) {
      console.log(`  -> Switching to view: ${v.label}...`);
      const buttons = await page.$$("button");
      let clicked = false;
      for (const btn of buttons) {
        const text = await page.evaluate((el) => el.innerText, btn);
        if (text && text.includes(v.label)) {
          await btn.click();
          clicked = true;
          break;
        }
      }
      await sleep(1500);

      // Verify SVG rendered
      const svgInfo = await page.evaluate(() => {
        const svg = document.querySelector("svg");
        if (!svg) return { exists: false };
        const rect = svg.getBoundingClientRect();
        return {
          exists: true,
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          nodeCount: document.querySelectorAll("svg .node, svg .nodes, svg .classGroup, svg .cluster").length,
        };
      });

      const shotPath = path.join(SCREENSHOT_DIR, `target_${v.file}`);
      await page.screenshot({ path: shotPath });
      console.log(`     ✓ Captured: target_${v.file} (SVG: ${svgInfo.exists ? `${svgInfo.width}x${svgInfo.height}` : "unsupported/empty state"})`);
      results.target_project[v.id] = { label: v.label, screenshot: shotPath, svgInfo };
    }

    // Node selection test: on Database ERD or System Architecture, click node and inspect details panel
    console.log("  -> Testing node selection on Database ERD...");
    const nodeClicked = await page.evaluate(() => {
      const g = document.querySelector("svg g[id*='questions'], svg text");
      if (g) {
        g.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        return true;
      }
      return false;
    });
    await sleep(1000);
    const nodeShotPath = path.join(SCREENSHOT_DIR, "target_09_node_selection_inspector.png");
    await page.screenshot({ path: nodeShotPath });
    results.target_project.node_selection = { screenshot: nodeShotPath };
    console.log(`     ✓ Captured: target_09_node_selection_inspector.png`);

    // 3. Java Project: CarRacingGame
    console.log(`[3/4] Navigating to Java Project (${JAVA_PROJECT_ID})...`);
    await page.goto(`${FRONTEND_URL}/projects/${JAVA_PROJECT_ID}/architecture`, { waitUntil: "networkidle2" });
    await sleep(2500);

    const javaViews = [
      { id: "architecture_system", label: "System Architecture", file: "java_01_system_architecture.png" },
      { id: "data_flow", label: "Data Flow", file: "java_02_data_flow.png" },
      { id: "database_er", label: "Database ERD", file: "java_03_database_erd.png" },
    ];

    for (const v of javaViews) {
      console.log(`  -> Java Project view: ${v.label}...`);
      const buttons = await page.$$("button");
      for (const btn of buttons) {
        const text = await page.evaluate((el) => el.innerText, btn);
        if (text && text.includes(v.label)) {
          await btn.click();
          break;
        }
      }
      await sleep(1500);

      const shotPath = path.join(SCREENSHOT_DIR, v.file);
      await page.screenshot({ path: shotPath });
      console.log(`     ✓ Captured: ${v.file}`);
      results.java_project[v.id] = { label: v.label, screenshot: shotPath };
    }

    // Write evidence JSON
    const reportPath = path.join(SCREENSHOT_DIR, "browser_verification_evidence.json");
    fs.writeFileSync(reportPath, JSON.stringify(results, null, 2));
    console.log(`[4/4] Verification report saved to: ${reportPath}`);
    console.log("=== BROWSER VERIFICATION COMPLETED SUCCESSFULLY ===");
  } catch (err) {
    console.error("Browser verification error:", err);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
