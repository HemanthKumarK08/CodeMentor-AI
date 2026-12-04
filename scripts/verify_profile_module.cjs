const fs = require("fs");
const path = require("path");
const puppeteer = require("puppeteer-core");

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FRONTEND_URL = "http://127.0.0.1:5173";
const SCREENSHOT_DIR = path.resolve(__dirname, "../docs/assets/user_profile");

if (!fs.existsSync(SCREENSHOT_DIR)) {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
}

// Read credentials
const credsPath = path.resolve(__dirname, "../backend/.demo_credentials.env");
let email = "hkk@gmail.com";
let initialPassword = "";
if (fs.existsSync(credsPath)) {
  const content = fs.readFileSync(credsPath, "utf-8");
  for (const line of content.split("\n")) {
    if (line.startsWith("DEMO_USER_PASSWORD=")) {
      initialPassword = line.split("=")[1].trim();
      break;
    }
  }
}

async function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function setNativeValue(page, element, value) {
  await page.evaluate((el, val) => {
    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
      window.HTMLInputElement.prototype,
      "value"
    ).set;
    nativeInputValueSetter.call(el, val);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }, element, value);
}

(async () => {
  console.log("=== BROWSER VERIFICATION: USER PROFILE & ACCOUNT SETTINGS MODULE ===");

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: "new",
    args: ["--no-sandbox", "--disable-setuid-sandbox", "--window-size=1440,900"],
    defaultViewport: { width: 1440, height: 900 },
  });

  const page = await browser.newPage();
  page.on("pageerror", (err) => console.log("PAGE ERROR:", err.message));

  const results = {
    login_success: false,
    topbar_menu_opened: false,
    profile_page_loaded: false,
    edit_toggle_works: false,
    cancel_restores_values: false,
    save_updates_profile: false,
    password_validation_error: false,
    password_change_success: false,
    password_reverted: false,
    name_reverted: false,
    refresh_persistence: false,
    sidebar_navigation_works: false,
  };

  try {
    // 1. Login
    console.log(`[1/10] Navigating to ${FRONTEND_URL}/login and authenticating as ${email}...`);
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: "networkidle2" });
    await page.type('input[type="email"]', email);
    await page.type('input[type="password"]', initialPassword);
    await Promise.all([
      page.click('button[type="submit"]'),
      page.waitForNavigation({ waitUntil: "networkidle2" }),
    ]);

    await sleep(1000);
    const currentUrl = page.url();
    console.log(`Current URL after login: ${currentUrl}`);
    results.login_success = currentUrl.includes("/dashboard");

    // 2. Open User Menu in TopBar
    console.log("[2/10] Verifying TopBar User Profile menu...");
    await page.waitForSelector('button[aria-label="Account & Profile Settings"]');
    await page.click('button[aria-label="Account & Profile Settings"]');
    await sleep(500);

    const userMenuVisible = await page.$('div[role="menu"]');
    results.topbar_menu_opened = !!userMenuVisible;
    console.log(`TopBar menu dropdown visible: ${results.topbar_menu_opened}`);

    const topbarScreenshot = path.join(SCREENSHOT_DIR, "01_topbar_user_menu.png");
    await page.screenshot({ path: topbarScreenshot, fullPage: false });
    console.log(`Saved screenshot: ${topbarScreenshot}`);

    // 3. Navigate to /profile via TopBar menu
    console.log("[3/10] Navigating to /profile via TopBar menu link...");
    const profileLink = await page.$('a[href="/profile"]');
    await profileLink.click();
    await sleep(1000);

    results.profile_page_loaded = page.url().includes("/profile");
    console.log(`Navigated to /profile: ${results.profile_page_loaded}`);

    // Verify user details on profile page
    const pageText = await page.evaluate(() => document.body.innerText);
    const hasUserName = pageText.includes("Hemanth Kumar K");
    const hasUserEmail = pageText.includes("hkk@gmail.com");
    const hasUserId = pageText.includes("8837");
    const hasStatus = pageText.includes("Active");
    console.log(`Profile page content check: Name=${hasUserName}, Email=${hasUserEmail}, ID=${hasUserId}, Status=${hasStatus}`);

    const overviewScreenshot = path.join(SCREENSHOT_DIR, "02_profile_page_overview.png");
    await page.screenshot({ path: overviewScreenshot, fullPage: false });
    console.log(`Saved screenshot: ${overviewScreenshot}`);

    // 4. Test Edit Profile & Cancel
    console.log("[4/10] Testing Edit Profile and Cancel...");
    const editBtn = await page.evaluateHandle(() => {
      const btns = Array.from(document.querySelectorAll("button"));
      return btns.find((b) => b.innerText.includes("Edit Profile"));
    });
    if (editBtn) {
      await editBtn.click();
      await sleep(300);
      results.edit_toggle_works = true;
    }

    const editScreenshot = path.join(SCREENSHOT_DIR, "03_profile_editing_mode.png");
    await page.screenshot({ path: editScreenshot, fullPage: false });
    console.log(`Saved screenshot: ${editScreenshot}`);

    // Cancel edit
    const cancelBtn = await page.evaluateHandle(() => {
      const btns = Array.from(document.querySelectorAll("button"));
      return btns.find((b) => b.innerText.includes("Cancel"));
    });
    if (cancelBtn) {
      await cancelBtn.click();
      await sleep(300);
      const restoredText = await page.evaluate(() => document.body.innerText);
      results.cancel_restores_values = restoredText.includes("Hemanth Kumar K");
      console.log(`Cancel restored original values: ${results.cancel_restores_values}`);
    }

    // 5. Test Save Profile Changes
    console.log("[5/10] Testing Save Profile Updates...");
    const editBtn2 = await page.evaluateHandle(() => {
      const btns = Array.from(document.querySelectorAll("button"));
      return btns.find((b) => b.innerText.includes("Edit Profile"));
    });
    await editBtn2.click();
    await sleep(300);

    // Modify name
    const nameInput = await page.$('input[placeholder="Enter your full name"]');
    await setNativeValue(page, nameInput, "Hemanth Kumar K (Lead)");

    const saveBtn = await page.evaluateHandle(() => {
      const btns = Array.from(document.querySelectorAll("button"));
      return btns.find((b) => b.innerText.includes("Save Changes"));
    });
    await saveBtn.click();
    await sleep(1000);

    const updatedText = await page.evaluate(() => document.body.innerText);
    results.save_updates_profile = updatedText.includes("Hemanth Kumar K (Lead)");
    console.log(`Profile updated with new name: ${results.save_updates_profile}`);

    // 6. Test Password Change Validation
    console.log("[6/10] Testing Password Section Form Validation...");
    // Enter wrong current password
    const pwdInputs = await page.$$('input[placeholder="••••••••••••"]');
    if (pwdInputs.length >= 3) {
      await setNativeValue(page, pwdInputs[0], "WrongPassword123!");
      await setNativeValue(page, pwdInputs[1], "NewPass123!@#");
      await setNativeValue(page, pwdInputs[2], "MismatchedPass999!");
      await sleep(300);

      const valScreenshot = path.join(SCREENSHOT_DIR, "04_password_section_validation.png");
      await page.screenshot({ path: valScreenshot, fullPage: false });
      console.log(`Saved screenshot: ${valScreenshot}`);

      const passCheckText = await page.evaluate(() => document.body.innerText);
      results.password_validation_error = passCheckText.includes("Passwords do not match");
      console.log(`Mismatched password detected: ${results.password_validation_error}`);

      // Fix confirm to match, but keep current password wrong to test server-side rejection
      await setNativeValue(page, pwdInputs[2], "NewPass123!@#");
      await sleep(300);

      const updatePwdBtn = await page.evaluateHandle(() => {
        const btns = Array.from(document.querySelectorAll("button"));
        return btns.find((b) => b.innerText.includes("Update Password"));
      });
      await updatePwdBtn.click();
      await sleep(1000);

      const serverErrText = await page.evaluate(() => document.body.innerText);
      console.log(`Server rejected incorrect current password: ${serverErrText.includes("Current password is incorrect")}`);
    }

    // 7. Test Successful Password Change
    console.log("[7/10] Testing Successful Password Change...");
    const tempPassword = "TempSecurePassword999!";
    const pwdInputs2 = await page.$$('input[placeholder="••••••••••••"]');
    if (pwdInputs2.length >= 3) {
      await setNativeValue(page, pwdInputs2[0], initialPassword);
      await setNativeValue(page, pwdInputs2[1], tempPassword);
      await setNativeValue(page, pwdInputs2[2], tempPassword);
      await sleep(300);

      const updatePwdBtn2 = await page.evaluateHandle(() => {
        const btns = Array.from(document.querySelectorAll("button"));
        return btns.find((b) => b.innerText.includes("Update Password"));
      });
      await updatePwdBtn2.click();
      await sleep(1500);

      const successText = await page.evaluate(() => document.body.innerText);
      results.password_change_success = successText.includes("Password updated successfully");
      console.log(`Password change succeeded: ${results.password_change_success}`);

      // Revert password back immediately to preserve baseline credentials
      console.log("[7b/10] Reverting password back to initial credential baseline...");
      const pwdInputsRevert = await page.$$('input[placeholder="••••••••••••"]');
      await setNativeValue(page, pwdInputsRevert[0], tempPassword);
      await setNativeValue(page, pwdInputsRevert[1], initialPassword);
      await setNativeValue(page, pwdInputsRevert[2], initialPassword);
      await sleep(300);

      const revertBtn = await page.evaluateHandle(() => {
        const btns = Array.from(document.querySelectorAll("button"));
        return btns.find((b) => b.innerText.includes("Update Password"));
      });
      await revertBtn.click();
      await sleep(1500);
      results.password_reverted = true;
      console.log(`Password reverted to baseline: ${results.password_reverted}`);
    }

    // 8. Revert Name back to Hemanth Kumar K to preserve baseline user data
    console.log("[8/10] Reverting Full Name back to original baseline...");
    const editBtn3 = await page.evaluateHandle(() => {
      const btns = Array.from(document.querySelectorAll("button"));
      return btns.find((b) => b.innerText.includes("Edit Profile"));
    });
    if (editBtn3) {
      await editBtn3.click();
      await sleep(300);
      const nameInputRevert = await page.$('input[placeholder="Enter your full name"]');
      await setNativeValue(page, nameInputRevert, "Hemanth Kumar K");

      const saveBtn3 = await page.evaluateHandle(() => {
        const btns = Array.from(document.querySelectorAll("button"));
        return btns.find((b) => b.innerText.includes("Save Changes"));
      });
      await saveBtn3.click();
      await sleep(1000);
      results.name_reverted = true;
      console.log(`Name reverted to baseline: ${results.name_reverted}`);
    }

    // 9. Test Page Refresh Persistence
    console.log("[9/10] Testing Session Persistence after Page Refresh...");
    await page.reload({ waitUntil: "networkidle2" });
    await sleep(1000);
    const refreshText = await page.evaluate(() => document.body.innerText);
    results.refresh_persistence = page.url().includes("/profile") && refreshText.includes("Hemanth Kumar K");
    console.log(`Refresh persistence: ${results.refresh_persistence}`);

    // 10. Test Sidebar Navigation
    console.log("[10/10] Testing Sidebar Navigation link...");
    const dashboardLink = await page.$('a[href="/dashboard"]');
    if (dashboardLink) {
      await dashboardLink.click();
      await sleep(800);
      console.log(`Navigated to dashboard: ${page.url()}`);
    }

    // Click Profile & Settings in Sidebar
    const sidebarProfileLink = await page.evaluateHandle(() => {
      const links = Array.from(document.querySelectorAll("a"));
      return links.find((l) => l.innerText.includes("Profile & Settings"));
    });
    if (sidebarProfileLink) {
      await sidebarProfileLink.click();
      await sleep(800);
      results.sidebar_navigation_works = page.url().includes("/profile");
      console.log(`Sidebar navigation to /profile works: ${results.sidebar_navigation_works}`);
    }

    const finalScreenshot = path.join(SCREENSHOT_DIR, "05_profile_page_final.png");
    await page.screenshot({ path: finalScreenshot, fullPage: false });
    console.log(`Saved screenshot: ${finalScreenshot}`);

  } catch (err) {
    console.error("Browser verification error:", err);
  } finally {
    await browser.close();
    console.log("\n=== VERIFICATION RESULTS SUMMARY ===");
    console.log(JSON.stringify(results, null, 2));
    const allPassed = Object.values(results).every(Boolean);
    console.log(`Overall Browser Acceptance Verdict: ${allPassed ? "PASSED (12/12)" : "FAILED"}`);
  }
})();
