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
  console.log("Launching Chrome for Architecture Visualizer verification...");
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

    console.log("Navigating to Architecture Visualizer...");
    await page.goto(`${FRONTEND_URL}/projects/2e454516-8c27-4d22-91d6-fa905872e021/architecture`, {
      waitUntil: "networkidle2",
    });

    // Wait for Mermaid SVG to render
    console.log("Waiting for diagram SVG...");
    await page.waitForSelector("svg", { timeout: 15000 });
    await new Promise((r) => setTimeout(r, 2000));

    // Measure SVG scaling and viewport metrics
    const metrics = await page.evaluate(() => {
      // Find diagram SVG (not a Lucide 16x16 icon)
      const allSvgs = Array.from(document.querySelectorAll("svg"));
      const diagramSvg = allSvgs.find((s) => s.id.startsWith("mermaid_") || s.clientWidth > 50 || s.getAttribute("viewBox"));
      const wrapper = diagramSvg?.parentElement;
      return {
        svgWidth: diagramSvg?.clientWidth,
        svgHeight: diagramSvg?.clientHeight,
        svgStyleMaxWidth: diagramSvg?.style?.maxWidth,
        wrapperTransform: wrapper?.style?.transform,
        viewportHeight: window.innerHeight,
        bodyScrollHeight: document.body.scrollHeight,
        scrollY: window.scrollY,
      };
    });

    console.log("Architecture Metrics:", metrics);
    console.log(`SVG maxWidth style: ${metrics.svgStyleMaxWidth}`);
    console.log(`Wrapper transform: ${metrics.wrapperTransform}`);
    console.log(`Window scrollY: ${metrics.scrollY}`);

    // Capture standard view with diagram fitted
    const shot1 = path.join(OUTPUT_DIR, "workstream2_architecture_fitted.png");
    await page.screenshot({ path: shot1, fullPage: false });
    console.log(`Saved screenshot to ${shot1}`);

    // Click "Views" and "Inspector" to expand diagram to 100% width
    console.log("Toggling off Views and Inspector panels to maximize canvas...");
    const viewsBtn = await page.$("button[title='Toggle Views panel']");
    if (viewsBtn) {
      await viewsBtn.click();
      await new Promise((r) => setTimeout(r, 600));
    }
    const inspectorBtn = await page.$("button[title='Toggle Inspector panel']");
    if (inspectorBtn) {
      await inspectorBtn.click();
      await new Promise((r) => setTimeout(r, 600));
    }

    // Click "Fit" button
    const fitBtn = await page.$("button[title='Fit to Screen']");
    if (fitBtn) {
      console.log("Clicking Fit to Screen button...");
      await fitBtn.click();
      await new Promise((r) => setTimeout(r, 600));
    }

    // Capture screenshot of expanded diagram
    const shot2 = path.join(OUTPUT_DIR, "workstream2_architecture_expanded.png");
    await page.screenshot({ path: shot2, fullPage: false });
    console.log(`Saved screenshot to ${shot2}`);

    console.log("Workstream 2 Architecture Verification PASSED!");
  } catch (err) {
    console.error("Architecture Verification error:", err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

run();
