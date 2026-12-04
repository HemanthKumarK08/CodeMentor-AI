const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const TARGET_PROJECT_ID = "03ccc4bd-922d-4965-8cbd-c655cec80050";
const JAVA_PROJECT_ID = "2e454516-8c27-4d22-91d6-fa905872e021";
const SCREENSHOT_DIR = path.resolve(__dirname, "../docs/assets/stage_2_1_reconciliation");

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
  console.log("=== STAGE 2.1 BROWSER VERIFICATION: FINAL ACCURACY CORRECTIONS ===");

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
      for (const btn of buttons) {
        const text = await page.evaluate((el) => el.innerText, btn);
        if (text && text.includes(v.label)) {
          await btn.click();
          break;
        }
      }
      await sleep(1500);

      const shotPath = path.join(SCREENSHOT_DIR, `target_${v.file}`);
      await page.screenshot({ path: shotPath });
      console.log(`     ✓ Captured: target_${v.file}`);
      results.target_project[v.id] = { label: v.label, screenshot: shotPath };
    }

    // Interactive Class Selection: Click InterviewApp (main.py) and capture Inspector
    console.log("  -> Testing class selection on InterviewApp (main.py)...");
    // Switch to class diagram
    for (const btn of await page.$$("button")) {
      const text = await page.evaluate((el) => el.innerText, btn);
      if (text && text.includes("Class Diagram")) {
        await btn.click();
        break;
      }
    }
    await sleep(1000);

    const clickedMainClass = await page.evaluate(() => {
      const nodes = Array.from(document.querySelectorAll("svg .node, svg .classGroup, svg g[id*='class']"));
      const mainNode = nodes.find(n => n.textContent && n.textContent.includes("main.py"));
      if (mainNode) {
        mainNode.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        return true;
      }
      return false;
    });
    await sleep(1000);
    const mainClassShot = path.join(SCREENSHOT_DIR, "target_09_class_selection_main.png");
    await page.screenshot({ path: mainClassShot });
    console.log(`     ✓ Captured: target_09_class_selection_main.png (clicked: ${clickedMainClass})`);

    // Interactive Class Selection: Click InterviewApp (edit.py) and capture Inspector
    console.log("  -> Testing class selection on InterviewApp (edit.py)...");
    const clickedEditClass = await page.evaluate(() => {
      const nodes = Array.from(document.querySelectorAll("svg .node, svg .classGroup, svg g[id*='class']"));
      const editNode = nodes.find(n => n.textContent && n.textContent.includes("edit.py"));
      if (editNode) {
        editNode.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        return true;
      }
      return false;
    });
    await sleep(1000);
    const editClassShot = path.join(SCREENSHOT_DIR, "target_10_class_selection_edit.png");
    await page.screenshot({ path: editClassShot });
    console.log(`     ✓ Captured: target_10_class_selection_edit.png (clicked: ${clickedEditClass})`);

    // 3. Java Project: CarRacingGame
    console.log(`[3/4] Navigating to Java Project (${JAVA_PROJECT_ID})...`);
    await page.goto(`${FRONTEND_URL}/projects/${JAVA_PROJECT_ID}/architecture`, { waitUntil: "networkidle2" });
    await sleep(2500);

    const javaViews = [
      { id: "architecture_system", label: "System Architecture", file: "java_01_system_architecture.png" },
      { id: "class_diagram", label: "Class Diagram", file: "java_02_class_diagram.png" },
      { id: "data_flow", label: "Data Flow", file: "java_03_data_flow.png" },
      { id: "database_er", label: "Database ERD", file: "java_04_database_erd.png" },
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
    const reportPath = path.join(SCREENSHOT_DIR, "stage_2_1_verification_evidence.json");
    fs.writeFileSync(reportPath, JSON.stringify(results, null, 2));
    console.log(`[4/4] Verification report saved to: ${reportPath}`);
    console.log("=== STAGE 2.1 BROWSER VERIFICATION COMPLETED SUCCESSFULLY ===");
  } catch (err) {
    console.error("Browser verification error:", err);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
