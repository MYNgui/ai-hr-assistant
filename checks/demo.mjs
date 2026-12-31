import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright-core";

const base = process.argv[2];
assert.match(base, /^http:\/\/127\.0\.0\.1:\d+$/);
const browser = await chromium.launch({
  channel:
    process.env.BROWSER_CHANNEL ||
    (process.platform === "win32" ? "msedge" : "chrome"),
  headless: true,
});
const errors = [];
const button = (page, name) => page.getByRole("button", { name, exact: true });
const link = (page, name) => page.getByRole("link", { name, exact: true });
const visible = (page, text) =>
  page.getByText(text, { exact: true }).first().waitFor();

async function login(role) {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
    locale: "en-GB",
  });
  page.setDefaultTimeout(20000);
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(base);
  await page.getByLabel("Email address").fill(role + "@example.com");
  const build = page.getByText(/^Build /);
  await build.waitFor();
  const revision = await build.locator("code").innerText();
  if (process.env.EXPECTED_BUILD) {
    assert.equal(revision, process.env.EXPECTED_BUILD);
  } else {
    assert.match(revision, /^[0-9a-f]{8}$/);
  }
  await page
    .locator("#password")
    .fill(process.env["DEMO_" + role.toUpperCase() + "_PASSWORD"]);
  await button(page, "Sign in").click();
  await link(page, "AI Assistant").waitFor();
  const response = await page.request.get(base + "/api/chat/conversations");
  assert.equal((await response.json()).provider, "demo");
  return page;
}
async function capture(page, name) {
  if (process.env.CAPTURE !== "1") return;
  await mkdir("docs/screenshots", { recursive: true });
  await page.mouse.move(0, 0);
  await page.screenshot({
    path: "docs/screenshots/" + name + ".png",
    animations: "disabled",
  });
}
async function ask(page, message) {
  await page.getByLabel("Message", { exact: true }).fill(message);
  await button(page, "Send").click();
  await button(page, "New chat").waitFor();
}
async function leave(page) {
  await link(page, "Leave").click();
  const year = page.getByLabel("Leave year");
  await year.fill("2027");
  await year.press("Enter");
  await visible(page, "Leave requests");
}
try {
  const hr = await login("hr");
  await visible(hr, "Aisha Morgan");
  await capture(hr, "directory");
  await link(hr, "Policies").click();
  await button(hr, "Upload policy").waitFor();
  await hr
    .locator("input[type=file]")
    .setInputFiles("examples/Annual Leave Policy.docx");
  await visible(hr, "Annual Leave Policy.docx");
  const employee = await login("employee");
  await link(employee, "Policies").click();
  await visible(employee, "Annual Leave Policy.docx");
  assert.equal(await button(employee, "Upload policy").count(), 0);
  await link(employee, "AI Assistant").click();
  await visible(employee, "Local demo");
  await ask(employee, "What is the annual leave policy?");
  const source = employee
    .locator("summary")
    .filter({ hasText: "Annual Leave Policy.docx" });
  await source.click();
  assert.match(await employee.locator("blockquote").innerText(), /16 days/);
  await capture(employee, "policy");
  await button(employee, "New chat").click();
  await ask(employee, "What is my leave balance for 2027?");
  await employee
    .getByText(/Annual leave · 14 days available/)
    .first()
    .waitFor();
  await button(employee, "New chat").click();
  await leave(employee);
  await button(employee, "Open AI Assistant").click();
  await ask(employee, "Can I apply for 3 days of annual leave in 2027?");
  await button(employee, "Check & review").waitFor();
  await employee.locator("[name=start_date]").fill("2027-01-04");
  await employee.locator("[name=end_date]").fill("2027-01-06");
  await employee.locator("[name=reason]").fill("Family trip");
  await button(employee, "Expand AI Assistant").click();
  assert.equal(
    await employee.locator("[name=reason]").inputValue(),
    "Family trip",
  );
  await button(employee, "Check & review").click();
  await button(employee, "Confirm & submit").waitFor();
  const history = async () =>
    (await employee.request.get(base + "/api/leave/requests?year=2027")).json();
  assert.deepEqual(await history(), []);
  await capture(employee, "review");
  await button(employee, "Return to quick chat").click();
  await button(employee, "Confirm & submit").waitFor();
  await capture(employee, "bubble");
  const confirmation = employee.waitForRequest(
    (r) => r.method() === "POST" && r.url().endsWith("/leave"),
  );
  await button(employee, "Confirm & submit").click();
  await employee.getByText(/Submitted for review/).waitFor();
  const sent = await confirmation;
  const replay = await employee.request.post(sent.url(), {
    data: sent.postDataJSON(),
    headers: { "X-HR-Request": "1" },
  });
  assert.equal(replay.status(), 409);
  const rows = await history();
  assert.equal(rows.length, 1);
  assert.equal(rows[0].status, "pending");
  assert.equal(rows[0].days, 3);
  await button(employee, "Minimize AI Assistant").click();
  await visible(employee, "0 approved · 3 pending");
  await leave(hr);
  await hr
    .getByLabel("Employee", { exact: true })
    .selectOption({ label: "Liam Chen · EMP-1001" });
  await visible(hr, "0 approved · 3 pending");
  await capture(hr, "queue");
  await button(hr, "Approve").click();
  await hr.locator("[name=comment]").fill("Enjoy your trip!");
  await button(hr, "Confirm approve").click();
  await visible(hr, "3 approved · 0 pending");
  await button(employee, "Refresh").click();
  await visible(employee, "Reviewer note: Enjoy your trip!");
  assert.equal((await history())[0].status, "approved");
  await employee.setViewportSize({ width: 390, height: 844 });
  await button(employee, "Open AI Assistant").click();
  await employee.getByText(/Submitted for review/).waitFor();
  assert(
    await employee.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await capture(employee, "mobile");
  await button(employee, "Minimize AI Assistant").click();
  await button(hr, "Sign out").click();
  await button(hr, "Sign in").waitFor();
  assert.equal((await hr.request.get(base + "/api/auth/me")).status(), 401);
  assert.deepEqual(errors, []);
  console.log(
    "PASS policy publication, citation, live balance, review, submission, HR approval, mobile and logout",
  );
} finally {
  await browser.close();
}
