const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const PROJECT_ID = "2e454516-8c27-4d22-91d6-fa905872e021";
const SCREENSHOT_DIR = path.resolve(__dirname, "../docs/assets/acceptance");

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
  console.log("=== WORKSTREAM 1 & 5 VERIFICATION: BROWSER ARCHITECTURE VISUALIZER ===");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();
  page.on("pageerror", (err) => console.log("PAGE ERROR:", err.message));

  try {
    // Login
    console.log("[1/3] Logging in...");
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
    await page.type('input[type="email"]', "hkk@gmail.com");
    await page.type('input[type="password"]', password);
    await Promise.all([
      page.click('button[type="submit"]'),
      page.waitForNavigation({ waitUntil: "networkidle2" }),
    ]);
    console.log("✓ Logged in.");

    // Navigate to Architecture
    console.log("[2/3] Navigating to Architecture Visualizer...");
    await page.goto(`${FRONTEND_URL}/projects/${PROJECT_ID}/architecture`, { waitUntil: "networkidle2" });
    await sleep(2500);

    const views = [
      { key: "architecture_system", label: "System Architecture", supported: true },
      { key: "module_dependencies", label: "Module Dependencies", supported: true },
      { key: "class_diagram", label: "Class Diagram", supported: true },
      { key: "call_graph", label: "Call Graph", supported: true },
      { key: "execution_flow", label: "Execution Flow", supported: true },
      { key: "data_flow", label: "Data Flow", supported: true },
      { key: "api_routes", label: "API Routes", supported: false },
      { key: "database_er", label: "Database ER", supported: false },
    ];

    console.log("[3/3] Testing all 8 Architecture Views...");
    for (const v of views) {
      // Click view button by label
      await page.evaluate((label) => {
        const buttons = Array.from(document.querySelectorAll("button"));
        const btn = buttons.find((b) => b.textContent.includes(label));
        if (btn) btn.click();
      }, v.label);

      await sleep(2000);

      const metrics = await page.evaluate(() => {
        const svg = document.querySelector("svg[id^='mermaid_']");
        const loading = document.body.textContent.includes("Rendering architecture diagram...");
        const unsupported = document.body.textContent.includes("View Not Supported for This Repository");
        
        let svgDims = null;
        if (svg) {
          const rect = svg.getBoundingClientRect();
          const comp = window.getComputedStyle(svg);
          svgDims = {
            rectWidth: rect.width,
            rectHeight: rect.height,
            clientWidth: svg.clientWidth,
            clientHeight: svg.clientHeight,
            styleWidth: svg.style.width,
            styleHeight: svg.style.height,
            viewBox: svg.getAttribute("viewBox"),
          };
        }
        return { hasSvg: !!svg, svgDims, loading, unsupported };
      });

      console.log(`\nView: ${v.label} (${v.key})`);
      console.log(`  - Supported expected: ${v.supported}`);
      console.log(`  - Has Mermaid SVG: ${metrics.hasSvg}`);
      if (metrics.svgDims) {
        console.log(`  - Dimensions: ${metrics.svgDims.clientWidth}px x ${metrics.svgDims.clientHeight}px (style: ${metrics.svgDims.styleWidth} x ${metrics.svgDims.styleHeight})`);
        console.log(`  - ViewBox: ${metrics.svgDims.viewBox}`);
      }
      console.log(`  - Still loading: ${metrics.loading}`);
      console.log(`  - Unsupported state shown: ${metrics.unsupported}`);

      // Save screenshot
      const shotPath = path.join(SCREENSHOT_DIR, `arch_${v.key}.png`);
      await page.screenshot({ path: shotPath });
      console.log(`  - Screenshot saved: ${shotPath}`);

      if (v.supported) {
        if (!metrics.hasSvg || !metrics.svgDims || metrics.svgDims.clientWidth <= 0 || metrics.svgDims.clientHeight <= 0) {
          console.error(`  ❌ FAILED: SVG is missing or has zero dimensions!`);
        } else {
          console.log(`  ✅ PASSED: Diagram rendered with nonzero dimensions.`);
        }
      } else {
        if (metrics.unsupported) {
          console.log(`  ✅ PASSED: Honest empty state correctly displayed.`);
        } else {
          console.error(`  ❌ FAILED: Unsupported empty state not displayed!`);
        }
      }
    }

    // Capture main overview screenshot
    const mainShot = path.join(SCREENSHOT_DIR, "architecture_1440_viewport.png");
    await page.screenshot({ path: mainShot });
    console.log(`\nSaved main overview screenshot: ${mainShot}`);

  } catch (err) {
    console.error("Browser verification error:", err);
  } finally {
    await browser.close();
  }
})();
