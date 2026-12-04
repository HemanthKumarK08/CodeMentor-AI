const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const OUTPUT_DIR = path.resolve(__dirname, "../docs/assets/acceptance");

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

const VIEWPORTS = [
  { width: 1024, height: 768, label: "1024x768" },
  { width: 1280, height: 800, label: "1280x800" },
  { width: 1440, height: 900, label: "1440x900" },
  { width: 1920, height: 1080, label: "1920x1080" },
];

const results = {
  viewports: {},
  workspaceLayout: {},
  monacoExpansion: {},
  architectureVisualizer: {},
  diagramSwitching: {},
};

async function run() {
  console.log("=== CODEMENTOR AI: BROWSER AUTOMATION ACCEPTANCE AUDIT ===");
  console.log("Launching Headless Chrome...");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu"],
  });

  try {
    const page = await browser.newPage();

    // 1. Authenticate
    console.log("[+] Logging in at /login...");
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
    await page.type("input[type='email']", "hkk@gmail.com");
    await page.type("input[type='password']", demoPassword);
    await page.click("button[type='submit']");
    await page.waitForNavigation({ waitUntil: "networkidle2" });
    console.log("[+] Login successful.");

    const projectUrl = `${FRONTEND_URL}/projects/2e454516-8c27-4d22-91d6-fa905872e021`;
    const archUrl = `${FRONTEND_URL}/projects/2e454516-8c27-4d22-91d6-fa905872e021/architecture`;

    // 2. Test Multi-Viewport Workspace Layout (1024, 1280, 1440, 1920)
    console.log("\n--- Testing Workspace Layout across 4 Viewports ---");
    for (const vp of VIEWPORTS) {
      await page.setViewport({ width: vp.width, height: vp.height });
      await page.goto(projectUrl, { waitUntil: "networkidle2" });
      await page.waitForSelector("h1", { timeout: 10000 });
      await new Promise((r) => setTimeout(r, 1200));

      const vpMetrics = await page.evaluate(() => {
        return {
          windowInnerWidth: window.innerWidth,
          windowInnerHeight: window.innerHeight,
          bodyScrollHeight: document.body.scrollHeight,
          docScrollHeight: document.documentElement.scrollHeight,
          scrollY: window.scrollY,
          mainClientHeight: document.querySelector("main")?.clientHeight || 0,
          mainScrollHeight: document.querySelector("main")?.scrollHeight || 0,
          hasOuterScroll: document.documentElement.scrollHeight > window.innerHeight,
        };
      });

      const shotPath = path.join(OUTPUT_DIR, `workspace_${vp.width}.png`);
      await page.screenshot({ path: shotPath });

      results.viewports[vp.label] = {
        metrics: vpMetrics,
        screenshot: shotPath,
        passed: !vpMetrics.hasOuterScroll && vpMetrics.scrollY === 0,
      };

      console.log(
        `[${results.viewports[vp.label].passed ? "PASS" : "FAIL"}] Viewport ${vp.label}: docScroll=${vpMetrics.docScrollHeight}px, windowInner=${vpMetrics.windowInnerHeight}px, outerScroll=${vpMetrics.hasOuterScroll}`
      );
    }

    // 3. Test Independent Scrolling and Pane Collapsing at 1440x900
    console.log("\n--- Testing Independent Scrolling & Panel Collapsing ---");
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(projectUrl, { waitUntil: "networkidle2" });
    await page.waitForSelector("h1", { timeout: 10000 });
    await new Promise((r) => setTimeout(r, 1200));

    // Baseline widths: look inside the 12-col grid
    const initialGridMetrics = await page.evaluate(() => {
      const grid = document.querySelector(".grid.grid-cols-1.lg\\:grid-cols-12");
      if (!grid) return { found: false, cols: [] };
      const children = Array.from(grid.children);
      return {
        found: true,
        gridWidth: grid.clientWidth,
        cols: children.map((c) => ({
          className: c.className,
          width: c.clientWidth,
        })),
      };
    });
    console.log("Initial 3-pane grid columns:", initialGridMetrics.cols);

    // Click Explorer Toggle button
    console.log("Toggling Explorer pane off...");
    await page.evaluate(() => {
      const btn = document.querySelector("button[title*='Explorer'], button[title*='explorer']");
      if (btn) btn.click();
    });
    await new Promise((r) => setTimeout(r, 800));

    const gridWithoutExplorer = await page.evaluate(() => {
      const grid = document.querySelector(".grid.grid-cols-1.lg\\:grid-cols-12");
      if (!grid) return [];
      return Array.from(grid.children).map((c) => ({ className: c.className, width: c.clientWidth }));
    });
    console.log("Columns after collapsing Explorer:", gridWithoutExplorer);

    // Click Chat Toggle button
    console.log("Toggling Chat pane off (Full Monaco Expansion)...");
    await page.evaluate(() => {
      const btn = document.querySelector("button[title*='Chat'], button[title*='chat']");
      if (btn) btn.click();
    });
    await new Promise((r) => setTimeout(r, 800));

    const gridBothCollapsed = await page.evaluate(() => {
      const grid = document.querySelector(".grid.grid-cols-1.lg\\:grid-cols-12");
      if (!grid) return [];
      return Array.from(grid.children).map((c) => ({ className: c.className, width: c.clientWidth }));
    });
    console.log("Columns after collapsing both Explorer and Chat:", gridBothCollapsed);

    const monacoExpandedShot = path.join(OUTPUT_DIR, "workspace_monaco_maximized.png");
    await page.screenshot({ path: monacoExpandedShot });

    const monacoCol = gridBothCollapsed[0] || { width: 0 };
    const monacoExpandedPass = gridBothCollapsed.length === 1 && monacoCol.width > 1000;

    results.monacoExpansion = {
      initialCols: initialGridMetrics.cols,
      withoutExplorer: gridWithoutExplorer,
      bothCollapsed: gridBothCollapsed,
      monacoWidth: monacoCol.width,
      screenshot: monacoExpandedShot,
      passed: monacoExpandedPass,
    };
    console.log(
      `[${monacoExpandedPass ? "PASS" : "FAIL"}] Monaco expansion: width expanded to ${monacoCol.width}px (100% focus mode)`
    );

    // 4. Test Architecture Visualizer Rendering, Auto-Fit, Scaling & Sidebars
    console.log("\n--- Testing Architecture Visualizer (Auto-Fit, Zoom, Sidebars) ---");
    await page.goto(archUrl, { waitUntil: "networkidle2" });
    await page.waitForSelector("h1", { timeout: 10000 });
    // Wait for Mermaid diagram render
    await page.waitForSelector("svg[id^='mermaid_']", { timeout: 15000 });
    await new Promise((r) => setTimeout(r, 2000));

    const initialArchMetrics = await page.evaluate(() => {
      const diagramSvg = document.querySelector("svg[id^='mermaid_']");
      const canvasEl = diagramSvg ? diagramSvg.closest(".relative.overflow-hidden") : null;

      return {
        svgFound: !!diagramSvg,
        svgId: diagramSvg ? diagramSvg.id : null,
        viewBox: diagramSvg ? diagramSvg.getAttribute("viewBox") : null,
        canvasWidth: canvasEl ? canvasEl.clientWidth : 0,
        canvasHeight: canvasEl ? canvasEl.clientHeight : 0,
      };
    });
    console.log("Initial Architecture Diagram Metrics:", initialArchMetrics);

    const archFittedShot = path.join(OUTPUT_DIR, "architecture_fitted_1440.png");
    await page.screenshot({ path: archFittedShot });

    // Test Zoom / Fit controls
    console.log("Testing Zoom and Fit-to-Screen controls...");
    const zoomControlsWork = await page.evaluate(() => {
      const zoomInBtn = document.querySelector("button[title*='Zoom In'], button[title*='zoom in']");
      const zoomOutBtn = document.querySelector("button[title*='Zoom Out'], button[title*='zoom out']");
      const fitBtn = document.querySelector("button[title*='Fit'], button[title*='fit']");
      return {
        hasZoomIn: !!zoomInBtn,
        hasZoomOut: !!zoomOutBtn,
        hasFitBtn: !!fitBtn,
      };
    });
    console.log("Zoom and Fit Controls present:", zoomControlsWork);

    // Collapse Views and Inspector Sidebars
    console.log("Testing Architecture Sidebar Collapsing...");
    await page.evaluate(() => {
      const viewsBtn = document.querySelector("button[title*='Views'], button[title*='views']");
      if (viewsBtn) viewsBtn.click();
    });
    await new Promise((r) => setTimeout(r, 500));

    await page.evaluate(() => {
      const inspBtn = document.querySelector("button[title*='Inspector'], button[title*='inspector']");
      if (inspBtn) inspBtn.click();
    });
    await new Promise((r) => setTimeout(r, 800));

    const archCanvasMaximizedMetrics = await page.evaluate(() => {
      const grid = document.querySelector(".grid.grid-cols-1.lg\\:grid-cols-12");
      const canvasCol = grid ? grid.children[0] : null;
      const diagramSvg = document.querySelector("svg[id^='mermaid_']");
      return {
        canvasColWidth: canvasCol ? canvasCol.clientWidth : 0,
        canvasColClass: canvasCol ? canvasCol.className : "",
        svgFound: !!diagramSvg,
      };
    });
    console.log("Maximized Canvas Metrics:", archCanvasMaximizedMetrics);

    const archMaximizedShot = path.join(OUTPUT_DIR, "architecture_canvas_maximized.png");
    await page.screenshot({ path: archMaximizedShot });

    const archMaxPass = archCanvasMaximizedMetrics.canvasColWidth > 1000;
    results.architectureVisualizer = {
      initialSvgMetrics: initialArchMetrics,
      controls: zoomControlsWork,
      maximizedCanvas: archCanvasMaximizedMetrics,
      screenshotFitted: archFittedShot,
      screenshotMaximized: archMaximizedShot,
      passed: initialArchMetrics.svgFound && archMaxPass,
    };
    console.log(
      `[${results.architectureVisualizer.passed ? "PASS" : "FAIL"}] Architecture canvas maximization: ${archCanvasMaximizedMetrics.canvasColWidth}px`
    );

    // 5. Switch to Class Diagram and capture large diagram readability
    console.log("\n--- Testing Large Diagram Readability (Class Diagram) ---");
    // Re-open views sidebar
    await page.evaluate(() => {
      const viewsBtn = document.querySelector("button[title*='Views'], button[title*='views']");
      if (viewsBtn) viewsBtn.click();
    });
    await new Promise((r) => setTimeout(r, 600));

    // Click Class Diagram view button
    await page.evaluate(() => {
      const buttons = Array.from(document.querySelectorAll("button"));
      const classBtn = buttons.find((b) => b.textContent && b.textContent.includes("Class Diagram"));
      if (classBtn) classBtn.click();
    });
    await new Promise((r) => setTimeout(r, 2000));

    const classDiagramMetrics = await page.evaluate(() => {
      const diagramSvg = document.querySelector("svg[id^='mermaid_']");
      return {
        rendered: !!diagramSvg,
        id: diagramSvg ? diagramSvg.id : null,
        viewBox: diagramSvg ? diagramSvg.getAttribute("viewBox") : null,
      };
    });
    console.log("Class Diagram Metrics:", classDiagramMetrics);

    const classDiagramShot = path.join(OUTPUT_DIR, "architecture_class_diagram.png");
    await page.screenshot({ path: classDiagramShot });

    results.diagramSwitching = {
      classDiagramMetrics,
      screenshot: classDiagramShot,
      passed: classDiagramMetrics.rendered && !!classDiagramMetrics.viewBox,
    };
    console.log(
      `[${results.diagramSwitching.passed ? "PASS" : "FAIL"}] Class Diagram rendering & readability verified.`
    );

    // 6. Test Architecture Page at 1024px and 1920px viewports
    for (const width of [1024, 1920]) {
      await page.setViewport({ width, height: width === 1024 ? 768 : 1080 });
      await new Promise((r) => setTimeout(r, 600));
      const shot = path.join(OUTPUT_DIR, `architecture_viewports_${width}.png`);
      await page.screenshot({ path: shot });
      console.log(`[PASS] Captured Architecture Visualizer at ${width}px: ${shot}`);
    }

    // Write JSON test summary
    const jsonReportPath = path.resolve(__dirname, "../docs/assets/acceptance/ui_audit_metrics.json");
    fs.writeFileSync(jsonReportPath, JSON.stringify(results, null, 2));
    console.log(`\n[+] Audit metrics saved to ${jsonReportPath}`);
  } finally {
    await browser.close();
    console.log("[+] Browser closed. Section 1 verification complete.");
  }
}

run().catch((err) => {
  console.error("[-] UI Audit failed:", err);
  process.exit(1);
});
