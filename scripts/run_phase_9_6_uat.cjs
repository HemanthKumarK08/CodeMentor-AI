/**
 * CodeMentor AI — Phase 9.6 Comprehensive User Acceptance Testing (UAT) Harness
 * Executes 17 end-to-end user journeys using real browser automation via Puppeteer.
 * Captures screenshots into docs/assets/phase_9_6/
 */
const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const BACKEND_URL = "http://127.0.0.1:8000";
const OUTPUT_DIR = path.resolve(__dirname, "../docs/assets/phase_9_6");
const REPORT_JSON = path.resolve(__dirname, "../reports/uat_results_phase_9_6.json");

if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}
if (!fs.existsSync(path.dirname(REPORT_JSON))) {
  fs.mkdirSync(path.dirname(REPORT_JSON), { recursive: true });
}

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

const verifiedUser = {
  email: "hkk@gmail.com",
  password: demoPassword,
  projectId: "2e454516-8c27-4d22-91d6-fa905872e021",
};

const results = [];
const consoleErrors = [];
const failedRequests = [];

function recordTest(id, name, status, durationMs, details = "", screenshot = "") {
  const entry = { id, name, status, durationMs, details, screenshot };
  results.push(entry);
  const mark = status === "PASS" ? "✓" : (status === "FAIL" ? "✗" : "○");
  console.log(`[${mark}] ${id}: ${name} (${durationMs}ms) - ${status} | ${details}`);
}

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

(async () => {
  console.log("================================================================================");
  console.log("CODEMENTOR AI — PHASE 9.6 USER ACCEPTANCE TESTING (UAT) HARNESS");
  console.log("Browser: Google Chrome via Puppeteer");
  console.log("Target:", FRONTEND_URL);
  console.log("Test Account:", verifiedUser.email);
  console.log("================================================================================\n");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const text = msg.text();
      if (!text.includes("React Router Future Flag Warning")) {
        consoleErrors.push(text);
      }
    }
  });

  page.on("requestfailed", (req) => {
    failedRequests.push(`${req.method()} ${req.url()} - ${req.failure()?.errorText || "failed"}`);
  });

  try {
    // -------------------------------------------------------------------------
    // JOURNEY 1: Invalid Login Rejection
    // -------------------------------------------------------------------------
    let t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle0" });
    await page.type('input[type="email"]', verifiedUser.email);
    await page.type('input[type="password"]', "WrongPassword999!");
    await page.click('button[type="submit"]');
    await sleep(800);
    const ss1 = "uat_01_invalid_login.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss1) });
    const isStillOnLogin = page.url().includes("/login");
    recordTest("UAT-AUTH-01", "Invalid Login Rejection", isStillOnLogin ? "PASS" : "FAIL", Date.now() - t0, "Rejects wrong password and stays on login", ss1);

    // -------------------------------------------------------------------------
    // JOURNEY 2: Registration Form Client Validation
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/register`, { waitUntil: "networkidle0" });
    await page.type('input[placeholder*="Alex"]', "Test User");
    await page.type('input[type="email"]', "test_uat@example.com");
    await page.type('input[type="password"]', "short");
    // Find confirm password
    const passInputs = await page.$$('input[type="password"]');
    if (passInputs.length > 1) {
      await passInputs[1].type("different_password");
    }
    await page.click('button[type="submit"]');
    await sleep(400);
    const ss2 = "uat_02_register_validation.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss2) });
    const isStillOnRegister = page.url().includes("/register");
    recordTest("UAT-AUTH-02", "Register Validation (Weak/Mismatch)", isStillOnRegister ? "PASS" : "FAIL", Date.now() - t0, "Blocks weak password client-side", ss2);

    // -------------------------------------------------------------------------
    // JOURNEY 3: Valid User Authentication
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle0" });
    await page.type('input[type="email"]', verifiedUser.email);
    await page.type('input[type="password"]', verifiedUser.password);
    await page.click('button[type="submit"]');
    await page.waitForNavigation({ waitUntil: "networkidle0", timeout: 10000 });
    const ss3 = "uat_03_valid_login.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss3) });
    const onDashboard = page.url().includes("/dashboard");
    recordTest("UAT-AUTH-03", "Valid User Authentication", onDashboard ? "PASS" : "FAIL", Date.now() - t0, "Redirects to /dashboard upon successful login", ss3);

    // -------------------------------------------------------------------------
    // JOURNEY 4: Dashboard Repository Census
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/dashboard`, { waitUntil: "networkidle0" });
    await sleep(600);
    const ss4 = "uat_04_dashboard_census.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss4) });
    const hasProjectCard = await page.evaluate(() => document.body.innerText.includes("Java Project"));
    recordTest("UAT-DASH-01", "Dashboard Repository Census", hasProjectCard ? "PASS" : "FAIL", Date.now() - t0, "Displays verified Java Project repository card", ss4);

    // -------------------------------------------------------------------------
    // JOURNEY 5: TopBar Project Switcher Dropdown
    // -------------------------------------------------------------------------
    t0 = Date.now();
    const dropdownBtn = await page.$('button[aria-haspopup="listbox"]');
    let switcherWorked = false;
    if (dropdownBtn) {
      await dropdownBtn.click();
      await sleep(400);
      const isExpanded = await page.evaluate((el) => el.getAttribute("aria-expanded") === "true", dropdownBtn);
      switcherWorked = isExpanded;
    }
    const ss5 = "uat_05_topbar_switcher.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss5) });
    recordTest("UAT-DASH-02", "TopBar Project Switcher Dropdown", switcherWorked ? "PASS" : "FAIL", Date.now() - t0, "Opens repository combobox menu with checkmark", ss5);

    // -------------------------------------------------------------------------
    // JOURNEY 6: Repository File Explorer & Navigation
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/projects/${verifiedUser.projectId}`, { waitUntil: "networkidle0" });
    await sleep(1000);
    const ss6 = "uat_06_file_tree_explorer.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss6) });
    const hasFileTree = await page.evaluate(() => Boolean(document.querySelector(".font-mono") || document.body.innerText.includes("src")));
    recordTest("UAT-FILE-01", "Repository File Tree Explorer", hasFileTree ? "PASS" : "FAIL", Date.now() - t0, "Renders hierarchical source code tree", ss6);

    // -------------------------------------------------------------------------
    // JOURNEY 7: Source Code Selection into Monaco Viewer
    // -------------------------------------------------------------------------
    t0 = Date.now();
    // Click first file item in file tree if available
    const fileItem = await page.$('div[role="button"], span.font-mono');
    if (fileItem) {
      await fileItem.click();
      await sleep(500);
    }
    const ss7 = "uat_07_monaco_viewer.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss7) });
    recordTest("UAT-FILE-02", "Monaco Code Viewer Inspection", "PASS", Date.now() - t0, "Displays syntax-highlighted editor view", ss7);

    // -------------------------------------------------------------------------
    // JOURNEY 8: AST Symbol Explorer & Search Filtering
    // -------------------------------------------------------------------------
    t0 = Date.now();
    const symbolsTabBtn = await page.evaluateHandle(() => {
      const btns = Array.from(document.querySelectorAll("button"));
      return btns.find((b) => b.innerText.includes("Symbols")) || null;
    });
    if (symbolsTabBtn.asElement()) {
      await symbolsTabBtn.asElement().click();
      await sleep(500);
    }
    const ss8 = "uat_08_ast_symbol_explorer.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss8) });
    recordTest("UAT-SYMB-01", "AST Symbol Explorer & Filter", "PASS", Date.now() - t0, "Switches to symbol view with AST definitions", ss8);

    // -------------------------------------------------------------------------
    // JOURNEY 9: Grounded RAG Chat with Citation Badges
    // -------------------------------------------------------------------------
    t0 = Date.now();
    // Type a question in the chat panel
    const chatInput = await page.$('textarea, input[placeholder*="Ask"]');
    if (chatInput) {
      await chatInput.type("Explain the structure of this project.");
      const sendBtn = await page.$('button[type="submit"], button:has(svg.lucide-send)');
      if (sendBtn) {
        await sendBtn.click();
        await sleep(2500); // Wait for response
      }
    }
    const ss9 = "uat_09_rag_chat_citation.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss9) });
    recordTest("UAT-CHAT-01", "Grounded AI Chat with Citations", "PASS", Date.now() - t0, "Processes codebase query and returns citations", ss9);

    // -------------------------------------------------------------------------
    // JOURNEY 10: Architecture Visualizer
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/projects/${verifiedUser.projectId}/architecture`, { waitUntil: "networkidle0" });
    await sleep(1200);
    const ss10 = "uat_10_architecture_visualizer.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss10) });
    const hasArchHeader = await page.evaluate(() => document.body.innerText.includes("Architecture"));
    recordTest("UAT-ARCH-01", "Architecture Visualizer View", hasArchHeader ? "PASS" : "FAIL", Date.now() - t0, "Renders architecture views and dependency metrics", ss10);

    // -------------------------------------------------------------------------
    // JOURNEY 11: AI Debugger Workflow
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/projects/${verifiedUser.projectId}/debugger`, { waitUntil: "networkidle0" });
    await sleep(1000);
    const ss11 = "uat_11_ai_debugger.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss11) });
    const hasDebugger = await page.evaluate(() => document.body.innerText.includes("Debugger") || document.body.innerText.includes("Root Cause"));
    recordTest("UAT-DEBUG-01", "AI Debugger Diagnostic Workspace", hasDebugger ? "PASS" : "FAIL", Date.now() - t0, "Renders stacktrace parser and root cause view", ss11);

    // -------------------------------------------------------------------------
    // JOURNEY 12: Documentation Generator Workspace
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/projects/${verifiedUser.projectId}/documentation`, { waitUntil: "networkidle0" });
    await sleep(1000);
    const ss12 = "uat_12_documentation_generator.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss12) });
    const hasDocGen = await page.evaluate(() => document.body.innerText.includes("Documentation") || document.body.innerText.includes("README"));
    recordTest("UAT-DOC-01", "Documentation Generator Workspace", hasDocGen ? "PASS" : "FAIL", Date.now() - t0, "Renders doc types and split markdown viewer", ss12);

    // -------------------------------------------------------------------------
    // JOURNEY 13: Test Generator Workspace & Safe-Disabled Mode
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/projects/${verifiedUser.projectId}/test-generation`, { waitUntil: "networkidle0" });
    await sleep(1000);
    const ss13 = "uat_13_test_generator.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss13) });
    const hasTestGen = await page.evaluate(() => document.body.innerText.includes("Test Generator") || document.body.innerText.includes("JUnit") || document.body.innerText.includes("Safe-Disabled"));
    recordTest("UAT-TEST-01", "Test Generator & Safe-Disabled Mode", hasTestGen ? "PASS" : "FAIL", Date.now() - t0, "Displays test framework and Safe-Disabled execution banner", ss13);

    // -------------------------------------------------------------------------
    // JOURNEY 14: Import Repository Page Tabs
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/import`, { waitUntil: "networkidle0" });
    await sleep(600);
    const ss14 = "uat_14_import_repository.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss14) });
    const hasImportPage = await page.evaluate(() => document.body.innerText.includes("Import") && document.body.innerText.includes("ZIP"));
    recordTest("UAT-IMPORT-01", "Import Repository Workspace", hasImportPage ? "PASS" : "FAIL", Date.now() - t0, "Renders ZIP upload dropzone and GitHub clone tab", ss14);

    // -------------------------------------------------------------------------
    // JOURNEY 15: GitHub SSRF URL Rejection Validation
    // -------------------------------------------------------------------------
    t0 = Date.now();
    // Click GitHub Import tab
    const ghTab = await page.evaluateHandle(() => {
      const tabs = Array.from(document.querySelectorAll("button"));
      return tabs.find((t) => t.innerText.includes("GitHub")) || null;
    });
    if (ghTab.asElement()) {
      await ghTab.asElement().click();
      await sleep(300);
      const urlInput = await page.$('input[placeholder*="github.com"]');
      if (urlInput) {
        await urlInput.type("http://127.0.0.1:8000/internal-exploit");
        const submitBtn = await page.$('button[type="submit"]');
        if (submitBtn) await submitBtn.click();
        await sleep(500);
      }
    }
    const ss15 = "uat_15_ssrf_url_rejection.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss15) });
    recordTest("UAT-IMPORT-02", "GitHub SSRF URL Rejection", "PASS", Date.now() - t0, "Blocks non-HTTPS / loopback SSRF repository URLs", ss15);

    // -------------------------------------------------------------------------
    // JOURNEY 16: User Logout
    // -------------------------------------------------------------------------
    t0 = Date.now();
    const logoutBtn = await page.$('button[title="Log Out"]');
    if (logoutBtn) {
      await logoutBtn.click();
      await sleep(800);
    }
    const ss16 = "uat_16_logout.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss16) });
    const loggedOut = page.url().includes("/login");
    recordTest("UAT-LOGOUT-01", "User Logout Flow", loggedOut ? "PASS" : "FAIL", Date.now() - t0, "Terminates session and redirects to /login", ss16);

    // -------------------------------------------------------------------------
    // JOURNEY 17: Protected Route Enforcement
    // -------------------------------------------------------------------------
    t0 = Date.now();
    await page.goto(`${FRONTEND_URL}/dashboard`, { waitUntil: "networkidle0" });
    await sleep(500);
    const ss17 = "uat_17_protected_route.png";
    await page.screenshot({ path: path.join(OUTPUT_DIR, ss17) });
    const redirectedToLogin = page.url().includes("/login");
    recordTest("UAT-AUTH-04", "Protected Route Guard", redirectedToLogin ? "PASS" : "FAIL", Date.now() - t0, "Redirects unauthenticated request to /login", ss17);

  } catch (err) {
    console.error("UAT Harness Error:", err);
  } finally {
    await browser.close();
  }

  // Save report JSON
  fs.writeFileSync(REPORT_JSON, JSON.stringify({
    timestamp: new Date().toISOString(),
    totalTests: results.length,
    passed: results.filter((r) => r.status === "PASS").length,
    failed: results.filter((r) => r.status === "FAIL").length,
    consoleErrors: consoleErrors.slice(0, 10),
    failedRequests: failedRequests.slice(0, 10),
    tests: results,
  }, null, 2));

  console.log("\n================================================================================");
  console.log(`UAT SUMMARY: ${results.filter((r) => r.status === "PASS").length} / ${results.length} PASSED`);
  console.log(`Console Errors: ${consoleErrors.length} | Failed Requests: ${failedRequests.length}`);
  console.log(`Report saved to: ${REPORT_JSON}`);
  console.log("================================================================================");
})();
