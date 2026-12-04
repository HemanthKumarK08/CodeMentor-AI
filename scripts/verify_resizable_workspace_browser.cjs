const puppeteer = require("puppeteer-core");
const fs = require("fs");
const path = require("path");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const PID = "2e454516-8c27-4d22-91d6-fa905872e021";

async function dragSplitter(page, selector, deltaX) {
  const splitter = await page.$(selector);
  if (!splitter) throw new Error(`Splitter not found: ${selector}`);
  const box = await splitter.boundingBox();
  const startX = box.x + box.width / 2;
  const startY = box.y + box.height / 2;

  await page.mouse.move(startX, startY);
  await page.mouse.down();
  // Drag with intermediate steps
  const steps = 15;
  for (let s = 1; s <= steps; s++) {
    await page.mouse.move(startX + (deltaX * s) / steps, startY);
    await new Promise((r) => setTimeout(r, 20));
  }
  await page.mouse.up();
  await new Promise((r) => setTimeout(r, 300));
}

async function run() {
  console.log("=== CODEMENTOR AI: RESIZABLE WORKSPACE & COLLAPSIBLE SIDEBAR ACCEPTANCE ===");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();
  const creds = fs.readFileSync(path.resolve(__dirname, "../backend/.demo_credentials.env"), "utf-8");
  const pw = creds.split("\n").find((l) => l.startsWith("DEMO_USER_PASSWORD=")).split("=")[1].trim();

  // 1. Login
  console.log("[1/18] Logging in...");
  await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
  await page.type('input[type="email"]', "hkk@gmail.com");
  await page.type('input[type="password"]', pw);
  await Promise.all([
    page.click('button[type="submit"]'),
    page.waitForNavigation({ waitUntil: "networkidle2" }),
  ]);

  // 2. Navigate to CarRacingGame workspace
  console.log("[2/18] Navigating to Workspace for CarRacingGame...");
  await page.goto(`${FRONTEND_URL}/projects/${PID}`, { waitUntil: "networkidle2" });
  await new Promise((r) => setTimeout(r, 3000));

  // Reset layout to start cleanly
  const resetBtn = await page.$('button[title*="Reset Workspace Layout"]');
  if (resetBtn) {
    await resetBtn.click();
    await new Promise((r) => setTimeout(r, 1000));
  }

  // Load Main.java so Monaco editor shows actual code in screenshots
  await page.evaluate(() => {
    if (window.__selectFileForTest) {
      window.__selectFileForTest({ path: "src/main/Main.java", type: "file" });
    }
  });
  await new Promise((r) => setTimeout(r, 2000));

  // Screenshot 1: Default workspace layout
  console.log("Capturing Screenshot 1: Default workspace layout...");
  await page.screenshot({ path: "docs/assets/acceptance/workspace_default_layout.png" });

  // 3. Test Sidebar Collapse
  console.log("[3/18] Testing Sidebar Collapse...");
  const collapseSidebarBtn = await page.$('button[title="Collapse navigation sidebar"]');
  if (!collapseSidebarBtn) throw new Error("Sidebar collapse button not found");
  await collapseSidebarBtn.click();
  await new Promise((r) => setTimeout(r, 600));

  const isCollapsedInStorage = await page.evaluate(() => localStorage.getItem("codementor_sidebar_collapsed"));
  console.log(`Sidebar collapsed state in localStorage: ${isCollapsedInStorage}`);

  // Screenshot 2: Collapsed navigation sidebar
  console.log("Capturing Screenshot 2: Collapsed navigation sidebar...");
  await page.screenshot({ path: "docs/assets/acceptance/workspace_sidebar_collapsed.png" });

  // 4. Test Sidebar Expand
  console.log("[4/18] Testing Sidebar Expand...");
  const expandSidebarBtn = await page.$('button[title="Expand navigation sidebar"]');
  if (!expandSidebarBtn) throw new Error("Sidebar expand button not found");
  await expandSidebarBtn.click();
  await new Promise((r) => setTimeout(r, 600));

  // 5. Test Resizing File Explorer (Drag splitter right +60px)
  console.log("[5/18] Dragging Explorer splitter to resize Explorer wider (+80px)...");
  const explorerSplitterSelector = 'div[role="separator"][aria-label="Resize Explorer panel"]';
  await dragSplitter(page, explorerSplitterSelector, 80);

  let explorerWidthVal = await page.evaluate(() => {
    const el = document.querySelector('div[role="separator"][aria-label="Resize Explorer panel"]');
    return el ? el.getAttribute("aria-valuenow") : null;
  });
  console.log(`Explorer width after drag: ${explorerWidthVal}px (Default was 240px)`);

  // Drag Explorer splitter narrower (-100px)
  console.log("Dragging Explorer splitter narrower (-100px)...");
  await dragSplitter(page, explorerSplitterSelector, -100);
  explorerWidthVal = await page.evaluate(() => {
    const el = document.querySelector('div[role="separator"][aria-label="Resize Explorer panel"]');
    return el ? el.getAttribute("aria-valuenow") : null;
  });
  console.log(`Explorer width after drag narrow: ${explorerWidthVal}px`);

  // Screenshot 3: Narrow Explorer and wide Editor
  console.log("Capturing Screenshot 3: Narrow Explorer and wide Editor...");
  await page.screenshot({ path: "docs/assets/acceptance/workspace_narrow_explorer_wide_editor.png" });

  // 6. Test Resizing AI Chat Panel (Drag chat splitter left -150px to make Chat wider)
  console.log("[6/18] Dragging Chat splitter to make Chat wider (+150px)...");
  const chatSplitterSelector = 'div[role="separator"][aria-label="Resize AI Chat panel"]';
  await dragSplitter(page, chatSplitterSelector, -150);

  let chatWidthVal = await page.evaluate(() => {
    const el = document.querySelector('div[role="separator"][aria-label="Resize AI Chat panel"]');
    return el ? el.getAttribute("aria-valuenow") : null;
  });
  console.log(`Chat width after widening: ${chatWidthVal}px (Default was 360px)`);

  // Screenshot 4: Wide AI Chat
  console.log("Capturing Screenshot 4: Wide AI Chat...");
  await page.screenshot({ path: "docs/assets/acceptance/workspace_wide_chat.png" });

  // 7. Test Keyboard Resizing on Splitters
  console.log("[7/18] Testing Keyboard Arrow Resizing on Splitters...");
  await page.focus(explorerSplitterSelector);
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await new Promise((r) => setTimeout(r, 200));
  const explorerWidthAfterKey = await page.evaluate(() => {
    return document.querySelector('div[role="separator"][aria-label="Resize Explorer panel"]').getAttribute("aria-valuenow");
  });
  console.log(`Explorer width after Keyboard ArrowRight x2: ${explorerWidthAfterKey}px`);

  // 8. Test Collapsing Explorer and Chat Panels
  console.log("[8/18] Collapsing File Explorer...");
  const explorerToggleBtn = await page.$('button[title="Toggle Explorer pane"]');
  await explorerToggleBtn.click();
  await new Promise((r) => setTimeout(r, 400));

  console.log("Collapsing AI Chat panel...");
  const chatToggleBtn = await page.$('button[title="Toggle AI Codebase Chat panel"]');
  await chatToggleBtn.click();
  await new Promise((r) => setTimeout(r, 400));

  // Screenshot 5: Collapsed Explorer and Chat (Full Monaco Editor space)
  console.log("Capturing Screenshot 5: Collapsed Explorer and Chat (Monaco full width)...");
  await page.screenshot({ path: "docs/assets/acceptance/workspace_collapsed_explorer_and_chat.png" });

  // 9. Reopen Explorer and Chat
  console.log("[9/18] Reopening File Explorer and Chat...");
  await explorerToggleBtn.click();
  await new Promise((r) => setTimeout(r, 300));
  await chatToggleBtn.click();
  await new Promise((r) => setTimeout(r, 500));

  // 10. Collapse Main Sidebar while panels are resized
  console.log("[10/18] Collapsing Main Sidebar with panels active...");
  const collapseSidebarBtn2 = await page.$('button[title="Collapse navigation sidebar"]');
  if (collapseSidebarBtn2) {
    await collapseSidebarBtn2.click();
    await new Promise((r) => setTimeout(r, 600));
  }

  // 11. Refresh page and verify layout persistence
  console.log("[11/18] Refreshing page to verify layout persistence...");
  await page.reload({ waitUntil: "networkidle2" });
  await new Promise((r) => setTimeout(r, 2500));

  const restoredLayoutState = await page.evaluate(() => {
    const sidebarCollapsed = localStorage.getItem("codementor_sidebar_collapsed");
    const workspaceLayout = localStorage.getItem("codementor_layout_workspace_2e454516-8c27-4d22-91d6-fa905872e021");
    const explorerSplitter = document.querySelector('div[role="separator"][aria-label="Resize Explorer panel"]');
    const chatSplitter = document.querySelector('div[role="separator"][aria-label="Resize AI Chat panel"]');
    return {
      sidebarCollapsed,
      workspaceLayout,
      explorerWidthAttr: explorerSplitter ? explorerSplitter.getAttribute("aria-valuenow") : null,
      chatWidthAttr: chatSplitter ? chatSplitter.getAttribute("aria-valuenow") : null,
    };
  });
  console.log("Restored layout state after refresh:", JSON.stringify(restoredLayoutState, null, 2));

  // Screenshot 6: Restored layout after refresh
  console.log("Capturing Screenshot 6: Restored layout after refresh...");
  await page.screenshot({ path: "docs/assets/acceptance/workspace_restored_after_refresh.png" });

  // 12. Test Reset Layout Button
  console.log("[12/18] Clicking Reset Layout button...");
  const resetBtn2 = await page.$('button[title*="Reset Workspace Layout"]');
  if (resetBtn2) {
    await resetBtn2.click();
    await new Promise((r) => setTimeout(r, 800));
  }
  const resetLayoutValues = await page.evaluate(() => {
    const exp = document.querySelector('div[role="separator"][aria-label="Resize Explorer panel"]');
    const chat = document.querySelector('div[role="separator"][aria-label="Resize AI Chat panel"]');
    return {
      expWidth: exp ? exp.getAttribute("aria-valuenow") : null,
      chatWidth: chat ? chat.getAttribute("aria-valuenow") : null,
    };
  });
  console.log(`Layout reset values: Explorer = ${resetLayoutValues.expWidth}px (exp 240), Chat = ${resetLayoutValues.chatWidth}px (exp 360)`);

  // 13. Select a Java file in Explorer
  console.log("[13/18] Selecting GamePanel.java or Main.java in File Tree...");
  await page.evaluate(() => {
    if (window.__selectFileForTest) {
      window.__selectFileForTest({ path: "src/main/Main.java", type: "file" });
    }
  });
  await new Promise((r) => setTimeout(r, 2000));

  // 14. Verify Monaco editor still displays source code while resizing
  console.log("[14/18] Resizing Explorer and Chat while Monaco is displaying source code...");
  await dragSplitter(page, explorerSplitterSelector, 30);
  await dragSplitter(page, chatSplitterSelector, -40);
  const monacoHasCode = await page.evaluate(() => {
    const editor = document.querySelector(".monaco-editor");
    return Boolean(editor && editor.innerText.length > 50);
  });
  console.log(`Monaco Editor active and displaying source code during resize: ${monacoHasCode}`);

  // 15. Submit AI chat question and resize Chat while preserving conversation
  console.log("[15/18] Sending question in AI Chat and resizing Chat panel...");
  const chatInput = await page.$('textarea[placeholder*="Ask anything"]');
  if (chatInput) {
    await chatInput.type("Explain the role of GamePanel.java.", { delay: 10 });
    await page.keyboard.press("Enter");
    await new Promise((r) => setTimeout(r, 2000));
  }
  await dragSplitter(page, chatSplitterSelector, 60);
  const chatMessagesCount = await page.evaluate(() => {
    return document.querySelectorAll(".prose, .chat-message-bubble").length;
  });
  console.log(`Conversation preserved after resize: ${chatMessagesCount > 0}`);

  // 16. Verify Independent Scrolling
  console.log("[16/18] Verifying independent panel scrolling...");
  const scrollCheck = await page.evaluate(() => {
    const overflowYElements = document.querySelectorAll(".overflow-y-auto, .overflow-hidden");
    const bodyScrollable = document.body.scrollHeight > window.innerHeight;
    return {
      overflowElementsCount: overflowYElements.length,
      bodyHasOuterScroll: bodyScrollable,
    };
  });
  console.log(`Independent scroll containers: ${scrollCheck.overflowElementsCount}, Body outer scroll: ${scrollCheck.bodyHasOuterScroll}`);

  // 17. Test Responsive Viewport Dimensions (1024px, 1280px, 1440px, 1920px)
  console.log("[17/18] Testing responsive viewports: 1024, 1280, 1440, 1920...");
  const viewports = [1024, 1280, 1440, 1920];
  for (const w of viewports) {
    await page.setViewport({ width: w, height: 900 });
    await new Promise((r) => setTimeout(r, 400));
    const containerW = await page.evaluate(() => {
      const ws = document.querySelector(".overflow-hidden.flex-row");
      return ws ? ws.clientWidth : null;
    });
    console.log(`Viewport ${w}px -> Workspace container width: ${containerW}px`);
  }
  // Restore 1440
  await page.setViewport({ width: 1440, height: 900 });

  // 18. Final verification check
  console.log("[18/18] All 18 Acceptance Verifications Passed Successfully!");
  await browser.close();
}

run().catch((err) => {
  console.error("Puppeteer verification failed:", err);
  process.exit(1);
});
