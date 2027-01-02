import { spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { expect, test, type Locator, type Page } from "@playwright/test";
import { freshTotp, invalidateTotpWindow } from "./totp.mjs";

const password = process.env.SMOKE_PASSWORD || "pass12345";
const secret = process.env.SMOKE_TOTP_SECRET || "JBSWY3DPEHPK3PXP";
const openId = process.env.SMOKE_OPEN_ID;
const missingId = process.env.SMOKE_MISSING_ID;
const verifiedId = process.env.SMOKE_VERIFIED_ID;

async function choosePhotoChannels(page: Page) {
  await expect(page.getByText("This choice is completely optional and is not a condition of joining the club.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Select all", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Clear", exact: true })).toHaveCount(0);
  const choices = [
    ["Social media", "Agree"],
    ["Web page", "Decline"],
    ["Print media", "Agree"],
  ] as const;
  for (const [channel, choice] of choices) {
    const group = page.getByRole("group", { name: channel });
    await expect(group.getByRole("radio", { name: "Agree" })).not.toBeChecked();
    await expect(group.getByRole("radio", { name: "Decline" })).not.toBeChecked();
    await group.getByRole("radio", { name: choice }).check();
  }
}

async function signIn(page: Page, username: string) {
  await page.goto("/en/login");
  await page.getByRole("textbox", { name: "Username or email" }).fill(username);
  await page.getByRole("textbox", { name: "Password" }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByLabel("Code").waitFor();
  for (let attempt = 0; attempt < 2; attempt += 1) {
    await page.getByLabel("Code").fill(await freshTotp(secret));
    await page.getByRole("button", { name: "Continue" }).click();
    try {
      await page.waitForURL(/\/en\/dashboard/, { timeout: 8_000 });
      return;
    } catch (error) {
      if (attempt === 1) {
        throw error;
      }
      invalidateTotpWindow();
    }
  }
}

async function expectStaticLinkBorder(locator: Locator) {
  const style = await locator.evaluate((element) => {
    const computed = getComputedStyle(element);
    const probe = document.createElement("span");
    probe.style.color = "var(--guide-mark)";
    document.body.appendChild(probe);
    const link = getComputedStyle(probe).color;
    probe.remove();
    return {
      animationName: computed.animationName,
      borderTopWidth: computed.borderTopWidth,
      borderTopStyle: computed.borderTopStyle,
      borderTopColor: computed.borderTopColor,
      backgroundImage: computed.backgroundImage,
      link,
    };
  });
  expect(style.animationName).toBe("none");
  expect(style.borderTopWidth).toBe("1px");
  expect(style.borderTopStyle).toBe("solid");
  expect(style.backgroundImage).toBe("none");
  expect(style.borderTopColor).toBe(style.link);
}

async function expectRingDoesNotFill(highlight: Locator) {
  const outer = await highlight.evaluate((element) => getComputedStyle(element).backgroundImage);
  expect(outer).toBe("none");
  const ring = highlight.locator(".guide-run");
  const style = await ring.evaluate((element) => {
    const computed = getComputedStyle(element);
    return {
      backgroundImage: computed.backgroundImage,
      backgroundColor: computed.backgroundColor,
      borderTopWidth: computed.borderTopWidth,
      maskClip: computed.maskClip,
      maskComposite: computed.maskComposite,
      webkitMaskClip: computed.getPropertyValue("-webkit-mask-clip"),
      webkitMaskComposite: computed.getPropertyValue("-webkit-mask-composite"),
    };
  });
  expect(style.backgroundImage).toContain("conic-gradient");
  expect(style.backgroundColor).toBe("rgba(0, 0, 0, 0)");
  expect(style.borderTopWidth).toBe("1px");
  const mask = `${style.maskClip} ${style.webkitMaskClip} ${style.maskComposite} ${style.webkitMaskComposite}`.toLowerCase();
  expect(mask).toContain("padding-box");
  expect(mask).toMatch(/exclude|xor/);
}

async function expectStaticGuideChrome(page: Page, highlight: Locator, bubble: Locator) {
  await expectRingDoesNotFill(highlight);
  await expectStaticLinkBorder(bubble);
  await expectStaticLinkBorder(page.locator("[data-guide-nav]"));
}

test.describe.configure({ mode: "serial" });

test("a club admin signs in and sees the three card-check states", async ({ page }) => {
  test.skip(!openId || !missingId || !verifiedId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await expect(page).toHaveURL(/\/en\/dashboard\/club/);

  await page.goto(`/en/dashboard/club/members/${openId}/verify`);
  await expect(page.getByRole("heading", { name: "Check the card on a phone" })).toBeVisible();
  await expect(page.getByText("Enter the social security number on the club record")).toHaveCount(0);

  await page.goto(`/en/dashboard/club/members/${missingId}/verify`);
  await expect(page.getByText("Enter the social security number on the club record before this check.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Enter the social security number" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Check the card on a phone" })).toHaveCount(0);

  await page.goto(`/en/dashboard/club/members/${verifiedId}/verify`);
  await expect(page.getByRole("heading", { name: "Verified and locked" })).toBeVisible();
  await expect(page.getByText("The social security number and the name are verified. These fields are locked.")).toBeVisible();
  await expect(page.getByText("Verified on 29.11.2026")).toBeVisible();
  await expect(page.getByRole("link", { name: "Back to the member" })).toBeVisible();
  await expect(page.getByLabel("Reason")).toHaveCount(0);
  await page.getByRole("button", { name: "Need to correct something? Unlock fields" }).click();
  await expect(page.getByLabel("Reason")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Check the card on a phone" })).toHaveCount(0);
});

test("member and statement downloads are PDFs for the fake club", async ({ page }) => {
  test.skip(!openId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto(`/en/dashboard/club/members/${openId}`);
  await page.getByRole("button", { name: "Row actions" }).click();
  const statement = page.waitForEvent("download");
  await page.getByRole("menuitem", { name: "Download statement" }).click();
  const statementFile = await (await statement).createReadStream();
  const statementBytes = Buffer.concat(await readAll(statementFile));
  expect(pdfText(statementBytes)).toContain("Example Club");

  await page.getByRole("button", { name: "Row actions" }).click();
  await page.getByRole("menuitem", { name: "Download member data" }).click();
  const memberData = page.waitForEvent("download");
  await page.getByRole("button", { name: "PDF report" }).click();
  const memberBytes = Buffer.concat(await readAll(await (await memberData).createReadStream()));
  expect(memberBytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(pdfText(memberBytes)).toContain("Example Club");
});

test("an LTF admin can suspend a license, and an early lift restores it", async ({ page }) => {
  const licenseId = process.env.SMOKE_LICENSE_ID;
  const openMemberId = process.env.SMOKE_OPEN_ID;
  test.skip(!licenseId || !openMemberId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_OWNER_USERNAME || "smoke-owner");
  await page.goto("/en/dashboard/ltf/disciplinary");
  await expect(page.getByRole("heading", { name: "Disciplinary cases" })).toBeVisible();
  await page.getByRole("button", { name: "Open a draft" }).click();
  await page.locator("#disciplinary-member-search").fill("EXAMPLE");
  await page.getByRole("button", { name: /EXAMPLE Ada/ }).click();
  await page.locator("#disciplinary-facts").fill("Missed the bow at the Example Open.");
  await page.getByRole("checkbox", { name: "Suspend immediately" }).check();
  await page.getByRole("button", { name: "Save draft" }).click();
  await expect(page.getByText("Draft saved.")).toBeVisible();
  await page.getByRole("button", { name: "Send notice" }).click();
  await expect(page.getByText("Notice sent.")).toBeVisible();

  await page.goto("/en/dashboard/ltf/licenses");
  await expect(page.getByText("Suspended").first()).toBeVisible();
  await expect(page.getByText("Investigation").first()).toBeVisible();

  await page.goto(`/en/verify-license/${licenseId}`);
  await expect(page.getByRole("heading", { name: "License check" })).toBeVisible();
  await expect(page.getByText("Not valid")).toBeVisible();
  await expect(page.getByText("Smoke Annual")).toBeVisible();
  await expect(page.getByText("EXAMPLE")).toHaveCount(0);
  await expect(page.getByText("Ada")).toHaveCount(0);
  await expect(page.getByText("Investigation")).toHaveCount(0);
  await expect(page.getByText("Suspended")).toHaveCount(0);

  await page.goto("/en/dashboard/ltf/disciplinary");
  await page.getByText("EXAMPLE Ada").click();
  await page.getByRole("button", { name: "Lift the sanction" }).click();
  await page.locator("#disciplinary-lift-reason").fill("Medical clearance received.");
  await page.getByRole("button", { name: "Confirm lift" }).click();
  await expect(page.getByText("Sanction lifted.")).toBeVisible();

  await page.goto("/en/dashboard/ltf/licenses");
  await expect(page.getByText("Active").first()).toBeVisible();
  await page.goto(`/en/verify-license/${licenseId}`);
  await expect(page.getByText("Valid")).toBeVisible();
});

test("an LTF admin can record an open-ended ban and close it with a reason", async ({ page }) => {
  const licenseId = process.env.SMOKE_VERA_LICENSE_ID;
  test.skip(!licenseId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_OWNER_USERNAME || "smoke-owner");
  await page.goto("/en/dashboard/ltf/disciplinary");
  await page.getByRole("button", { name: "Open a draft" }).click();
  await expect(page.getByRole("button", { name: "Club", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByText("EXAMPLE Vera").click();
  await page.locator("#disciplinary-decision").selectOption("revocation");
  await page.locator("#disciplinary-decision-ban-mode").selectOption("open_ended");
  await page.locator("textarea").last().fill("Repeated refusal to follow the referee.");
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.getByRole("status").getByText("Decision recorded.")).toBeVisible();
  await expect(page.getByText("until lifted by LTF")).toBeVisible();

  await page.goto("/en/dashboard/ltf/licenses");
  await expect(page.getByText("Revoked").first()).toBeVisible();
  await page.goto(`/en/verify-license/${licenseId}`);
  await expect(page.getByText("Not valid")).toBeVisible();
  await expect(page.getByText("EXAMPLE")).toHaveCount(0);

  const otherClubId = process.env.SMOKE_OTHER_CLUB_ID;
  const veraSsn = process.env.SMOKE_VERA_SSN;
  const veraId = process.env.SMOKE_VERIFIED_ID;
  test.skip(!otherClubId || !veraSsn || !veraId, "Seed the second smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  const clubToken = await page.evaluate(() => window.localStorage.getItem("ltf_token"));
  const clubId = process.env.SMOKE_CLUB_ID;
  const unlocked = await page.request.post(`http://127.0.0.1:8000/api/members/${veraId}/verification/unlock/`, {
    headers: {
      Authorization: `Token ${clubToken}`,
      "X-Desk": `club_admin:${clubId}`,
    },
    data: { reason: "Smoke unlock so the old number can be reused." },
  });
  expect(unlocked.status(), await unlocked.text()).toBe(200);
  const changed = await page.request.patch(`http://127.0.0.1:8000/api/members/${veraId}/`, {
    headers: {
      Authorization: `Token ${clubToken}`,
      "X-Desk": `club_admin:${clubId}`,
    },
    data: {
      social_security_number: "1998040401298",
      social_security_country: "LU",
    },
  });
  expect(changed.status(), await changed.text()).toBe(200);
  const blocked = await page.request.post("http://127.0.0.1:8000/api/members/", {
    headers: {
      Authorization: `Token ${clubToken}`,
      "X-Desk": `club_admin:${otherClubId}`,
    },
    data: {
      first_name: "Vera",
      last_name: "EXAMPLE",
      club: Number(otherClubId),
      date_of_birth: "1990-01-01",
      sex: "F",
      social_security_number: veraSsn,
      social_security_country: "LU",
    },
  });
  expect(blocked.status()).toBe(400);
  const blockedBody = await blocked.text();
  expect(blockedBody).toContain("license_hold_active");
  expect(blockedBody).not.toContain("Repeated refusal");
  expect(blockedBody).not.toContain(veraSsn || "");

  await signIn(page, process.env.SMOKE_OWNER_USERNAME || "smoke-owner");
  await page.goto("/en/dashboard/ltf/disciplinary");
  await page.getByText("EXAMPLE Vera").click();
  await page.getByRole("button", { name: "Close the ban" }).click();
  await page.locator("#disciplinary-lift-reason").fill("The committee closed the ban.");
  await page.getByRole("button", { name: "Confirm lift" }).click();
  await expect(page.getByRole("status").getByText("Sanction lifted.")).toBeVisible();
});

test("a club committee admin can read a case document and a regular club admin cannot", async ({ page }) => {
  const licenseId = process.env.SMOKE_LICENSE_ID;
  test.skip(!licenseId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_COMMITTEE_USERNAME || "smoke-committee");
  await page.goto("/en/dashboard/club/disciplinary");
  await expect(page.getByRole("heading", { name: "Disciplinary cases" })).toBeVisible();
  await expect(page.getByText("EXAMPLE Ada")).toBeVisible();
  await page.getByText("EXAMPLE Ada").click();
  await expect(page.getByText("Missed the bow at the Example Open.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Record decision" })).toHaveCount(0);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "notice.txt" }).click();
  const notice = await download;
  expect(notice.suggestedFilename()).toBe("notice.txt");

  await page.goto("/en/login");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await expect(page.getByRole("link", { name: "Disciplinary" })).toHaveCount(0);
  await page.goto("/en/dashboard/club/disciplinary");
  await expect(page.getByText("License status only")).toBeVisible();
  await expect(page.getByText("Missed the bow at the Example Open.")).toHaveCount(0);
  await page.goto("/en/dashboard/club/licenses");
  await expect(page.getByText("Investigation").first()).toBeVisible();
});

test("the public license verify page opens without a login", async ({ page }) => {
  await page.goto("/en/verify-license/1");
  await expect(page.getByRole("heading", { name: "License check" })).toBeVisible();
});

test("the member can download their own file", async ({ page }) => {
  await signIn(page, process.env.SMOKE_MEMBER_USERNAME || "smoke-member");
  await page.goto("/en/dashboard/member");
  await page.getByRole("button", { name: "Download my data" }).click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "PDF report" }).click();
  const bytes = Buffer.concat(await readAll(await (await download).createReadStream()));
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  expect(pdfText(bytes)).toContain("Bea");
});

test("the order guide follows real clicks and does not place an order", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto("/en/dashboard/club/members");
  const row = page.locator("[data-guide='members.select-row']").first();
  await row.waitFor();
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Ordering licenses" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  const stepOne = page.getByRole("complementary", { name: /Step 1 of 8, Order a license/ });
  await expect(stepOne).toBeVisible();
  await page.waitForTimeout(400);
  await expect(stepOne).toBeVisible();

  await row.click();
  await expect(page.getByRole("complementary", { name: /Step 2 of 8, Order a license/ })).toBeVisible();
  await page.getByRole("button", { name: "Show all steps" }).click();
  await expect(page.getByRole("button", { name: "Show one step" })).toBeVisible();
  await row.click();
  await expect(row).not.toBeChecked();
  await row.click();
  await expect(row).toBeChecked();

  await page.getByRole("button", { name: "Actions", exact: true }).click();
  await page.getByRole("button", { name: "Order license" }).click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/members\/order-licenses/);
  await expect(page.getByRole("complementary", { name: /Step 4 of 8, Order a license/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Create order for/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Order created" })).toHaveCount(0);
});

test("the add-member guide follows real typing and does not save", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto("/en/dashboard/club/members");
  await page.locator("[data-guide='members.select-row']").first().waitFor();
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Adding a member" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  const stepOne = page.getByRole("complementary", { name: /Step 1 of 9, Add a member/ });
  await expect(stepOne).toBeVisible();
  await page.waitForTimeout(400);
  await expect(stepOne).toBeVisible();

  await page.locator("[data-guide='members.menu']").click();
  await expect(page.getByRole("complementary", { name: /Step 2 of 9, Add a member/ })).toBeVisible();
  await page.locator("[data-guide='members.create']").click();
  await expect(page.getByRole("complementary", { name: /Step 3 of 9, Add a member/ })).toBeVisible();
  await page.waitForTimeout(300);
  await expect(page.getByRole("complementary", { name: /Step 3 of 9, Add a member/ })).toBeVisible();

  await page.locator("[data-guide='member.last-name']").fill("Keller");
  await page.locator("[data-guide='member.last-name']").press("Tab");
  await expect(page.getByRole("complementary", { name: /Step 4 of 9, Add a member/ })).toBeVisible();
  await page.getByRole("button", { name: "Show all steps" }).click();
  await page.locator("[data-guide='member.first-name']").fill("Lea");
  await expect(page.locator("[data-guide='member.first-name']")).toHaveValue("Lea");
  await expect(page.getByRole("button", { name: "Create member" })).toBeVisible();
  await expect(page.getByText("The member is on the list.")).toHaveCount(0);
});

test("the import guide follows a real file and does not save", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto("/en/dashboard/club/members");
  await page.locator("[data-guide='members.select-row']").first().waitFor();
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Importing club data from a file" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  const stepOne = page.getByRole("complementary", { name: /Step 1 of 11, Import members/ });
  await expect(stepOne).toBeVisible();
  await page.waitForTimeout(400);
  await expect(stepOne).toBeVisible();

  await page.locator("[data-guide='members.menu']").click();
  await expect(page.getByRole("complementary", { name: /Step 2 of 11, Import members/ })).toBeVisible();
  await page.locator("[data-guide='members.import']").click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/members\/import/);
  await expect(page.getByRole("complementary", { name: /Step 3 of 11, Import members/ })).toBeVisible();

  await page.locator("[data-guide='import.update-mode']").click();
  await page.getByRole("option", { name: "Create new only (skip existing)" }).click();
  await expect(page.getByRole("complementary", { name: /Step 4 of 11, Import members/ })).toBeVisible();

  const chooserPromise = page.waitForEvent("filechooser");
  await page.locator("[data-guide='import.file']").click();
  const chooser = await chooserPromise;
  await chooser.setFiles({
    name: "new-members.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("Last name,First name,Date of birth\nKeller,Lea,14.03.2015\n"),
  });
  await expect(page.getByRole("complementary", { name: /Step 5 of 11, Import members/ })).toBeVisible();
  await page.locator("[data-guide='import.date-format']").click();
  await page.getByRole("option", { name: "DD.MM.YYYY" }).click();
  await expect(page.getByRole("complementary", { name: /Step 6 of 11, Import members/ })).toBeVisible();

  await page.getByRole("button", { name: "Show all steps" }).click();
  await page.locator("[data-guide='import.continue']").click();
  await expect(page.getByRole("complementary", { name: /Step 7 of 11, Import members/ })).toBeVisible();
  await page.locator("[data-guide='import.auto-map']").click();
  await expect(page.getByRole("complementary", { name: /Step 8 of 11, Import members/ })).toBeVisible();
  await expect(page.locator("[data-guide='import.preview']")).toBeVisible();
  await expect(page.getByText("Import succeeded")).toHaveCount(0);
});

test("a guide started on a member page opens the members list", async ({ page }) => {
  test.skip(!openId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto(`/en/dashboard/club/members/${openId}`);
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Ordering licenses" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/members$/);
  await expect(page).not.toHaveURL(/shop/);
  await expect(page.getByRole("complementary", { name: /Step 1 of 8, Order a license/ })).toBeVisible();
  await expect(page.locator("[data-guide='members.select-row']").first()).toBeVisible({ timeout: 20_000 });
});

test("a guide highlight moves onto the open Members menu", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto("/en/dashboard/club/members");
  await page.locator("[data-guide='members.select-row']").first().waitFor();
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Adding a member" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  const stepOne = page.getByRole("complementary", { name: /Step 1 of 9, Add a member/ });
  await expect(stepOne).toBeVisible();
  await expect(page.locator("[data-guide-highlight='members.menu']")).toBeVisible();
  await expectStaticGuideChrome(page, page.locator("[data-guide-highlight='members.menu']"), stepOne);

  await page.locator("[data-guide='members.menu']").click();
  const bubble = page.getByRole("complementary", { name: /Step 2 of 9, Add a member/ });
  const highlight = page.locator("[data-guide-highlight='members.create']");
  const item = page.locator("[data-guide='members.create']");
  await expect(bubble).toBeVisible();
  await expect(highlight).toBeVisible();
  await expect(item).toBeVisible();
  const bubbleBox = await bubble.boundingBox();
  const highlightBox = await highlight.boundingBox();
  const itemBox = await item.boundingBox();
  expect(bubbleBox && highlightBox && itemBox).toBeTruthy();
  expect(Math.abs((highlightBox?.y ?? 0) - (itemBox?.y ?? 0))).toBeLessThan(24);
  expect(Math.abs((highlightBox?.x ?? 0) - (itemBox?.x ?? 0))).toBeLessThan(24);
  expect((bubbleBox?.width ?? 0) > 80).toBe(true);
  expect((bubbleBox?.y ?? -1) >= 0).toBe(true);
  await expectRingDoesNotFill(highlight);
  await expectStaticLinkBorder(bubble);
});

test("the pay guide opens invoices and does not pay", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  let checkoutStarted = false;
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().includes("create-checkout-session")) {
      checkoutStarted = true;
    }
  });
  await page.goto("/en/dashboard/club/members");
  await page.locator("[data-guide='members.select-row']").first().waitFor();
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Paying the LTF" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/invoices$/);
  await expect(page).not.toHaveURL(/shop/);
  const stepOne = page.getByRole("complementary", { name: /Step 1 of 5, Pay an invoice/ });
  await expect(stepOne).toBeVisible();
  await expect(page.locator("[data-guide-highlight='invoice.accounting']")).toBeVisible();

  await page.locator("[data-guide='invoice.accounting']").click();
  const ledger = page.locator("[data-guide='invoice.ledger-ltf']");
  const ledgerHighlight = page.locator("[data-guide-highlight='invoice.ledger-ltf']");
  await expect(page.getByRole("complementary", { name: /Step 2 of 5, Pay an invoice/ })).toBeVisible();
  await expect(ledgerHighlight).toBeVisible();
  await expect(ledger).toBeVisible();
  const ledgerBox = await ledger.boundingBox();
  const ledgerHighlightBox = await ledgerHighlight.boundingBox();
  expect(Math.abs((ledgerHighlightBox?.y ?? 0) - (ledgerBox?.y ?? 0))).toBeLessThan(24);
  expect(Math.abs((ledgerHighlightBox?.x ?? 0) - (ledgerBox?.x ?? 0))).toBeLessThan(24);

  await ledger.click();
  await expect(page.getByRole("complementary", { name: /Step 3 of 5, Pay an invoice/ })).toBeVisible();

  const menu = page.locator("[data-guide='invoice.row-menu']");
  if ((await menu.count()) > 0) {
    await menu.first().click();
    const pay = page.locator("[data-guide='invoice.pay-now']").first();
    const payHighlight = page.locator("[data-guide-highlight='invoice.pay-now']");
    await expect(page.getByRole("complementary", { name: /Step 4 of 5, Pay an invoice/ })).toBeVisible();
    await expect(payHighlight).toBeVisible();
    await expect(pay).toBeVisible();
    const payBox = await pay.boundingBox();
    const payHighlightBox = await payHighlight.boundingBox();
    expect(Math.abs((payHighlightBox?.y ?? 0) - (payBox?.y ?? 0))).toBeLessThan(24);
    expect(Math.abs((payHighlightBox?.x ?? 0) - (payBox?.x ?? 0))).toBeLessThan(24);
  }
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/invoices$/);
  await expect(page.getByRole("heading", { name: "Payment successful" })).toHaveCount(0);
  expect(checkoutStarted).toBe(false);
});

test("the pay guide started on a member page opens the invoices list", async ({ page }) => {
  test.skip(!openId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto(`/en/dashboard/club/members/${openId}`);
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Paying the LTF" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/invoices$/);
  await expect(page).not.toHaveURL(/shop/);
  await expect(page.getByRole("complementary", { name: /Step 1 of 5, Pay an invoice/ })).toBeVisible();
  await expect(page.locator("[data-guide-highlight='invoice.accounting']")).toBeVisible();
});

test("the authenticator guide opens Security and does not enrol", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  let enrolmentStarted = false;
  page.on("request", (request) => {
    if (request.url().includes("/api/auth/mfa/totp") || request.url().includes("/api/auth/mfa/recovery")) {
      enrolmentStarted = true;
    }
  });
  await page.goto("/en/dashboard/club/members");
  await page.locator("[data-guide='members.select-row']").first().waitFor();
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("textbox", { name: "How do I…?" }).fill("authenticator");
  const card = page.getByRole("heading", { name: "Roles: who can do what" });
  await expect(card).toBeVisible();
  await card.locator("xpath=ancestor::li[1]").getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/members/);
  await expect(page).not.toHaveURL(/shop/);
  await expect(page.getByRole("complementary", { name: /Step 1 of 7, Set up the authenticator app/ })).toBeVisible();
  await expect(page.locator("[data-guide-highlight='header.more']")).toBeVisible();

  await page.locator("[data-guide='header.more']").click();
  const security = page.locator("[data-guide='mfa.security']");
  const securityHighlight = page.locator("[data-guide-highlight='mfa.security']");
  await expect(page.getByRole("complementary", { name: /Step 2 of 7, Set up the authenticator app/ })).toBeVisible();
  await expect(securityHighlight).toBeVisible();
  await expect(security).toBeVisible();
  const securityBox = await security.boundingBox();
  const securityHighlightBox = await securityHighlight.boundingBox();
  expect(Math.abs((securityHighlightBox?.y ?? 0) - (securityBox?.y ?? 0))).toBeLessThan(24);
  expect(Math.abs((securityHighlightBox?.x ?? 0) - (securityBox?.x ?? 0))).toBeLessThan(24);

  await security.click();
  const setup = page.locator("[data-guide='mfa.setup']");
  const setupHighlight = page.locator("[data-guide-highlight='mfa.setup']");
  await expect(page.getByRole("complementary", { name: /Step 3 of 7, Set up the authenticator app/ })).toBeVisible();
  await expect(setupHighlight).toBeVisible();
  await expect(setup).toBeVisible();
  const setupBox = await setup.boundingBox();
  const setupHighlightBox = await setupHighlight.boundingBox();
  expect(Math.abs((setupHighlightBox?.y ?? 0) - (setupBox?.y ?? 0))).toBeLessThan(24);
  expect(Math.abs((setupHighlightBox?.x ?? 0) - (setupBox?.x ?? 0))).toBeLessThan(24);
  await expect(page.getByText("Setup key")).toHaveCount(0);
  await expect(page.getByText("Two-step sign-in is on.")).toHaveCount(0);
  expect(enrolmentStarted).toBe(false);
});

test("the authenticator guide started on a member page stays there", async ({ page }) => {
  test.skip(!openId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto(`/en/dashboard/club/members/${openId}`);
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("textbox", { name: "How do I…?" }).fill("authenticator");
  await page.getByRole("heading", { name: "Roles: who can do what" }).locator("xpath=ancestor::li[1]").getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(new RegExp(`/en/dashboard/club/members/${openId}$`));
  await expect(page).not.toHaveURL(/shop/);
  await expect(page.getByRole("complementary", { name: /Step 1 of 7, Set up the authenticator app/ })).toBeVisible();
  await expect(page.locator("[data-guide-highlight='header.more']")).toBeVisible();
});

test("the import guide started on a member page opens the members list", async ({ page }) => {
  test.skip(!openId, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto(`/en/dashboard/club/members/${openId}`);
  await page.getByRole("button", { name: "Help" }).click();
  await page.getByRole("button", { name: "Importing club data from a file" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(/\/en\/dashboard\/club\/members$/);
  await expect(page).not.toHaveURL(/shop/);
  await expect(page.getByRole("complementary", { name: /Step 1 of 11, Import members/ })).toBeVisible();
});

test("a tiny import can be checked, saved, and undone", async ({ page }) => {
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto("/en/dashboard/club/data");
  await page.getByRole("tab", { name: "Import" }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "smoke-members.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      "# keys: last_name,first_name\nLast name,First name\nlast_name,first_name\nSMOKEIMPORT,Bea\n",
    ),
  });
  await page.getByRole("button", { name: "Upload" }).click();
  await page.getByRole("button", { name: "Check the rows" }).click();
  await expect(page.getByText(/to add/)).toBeVisible();
  await page.getByRole("button", { name: /Import/ }).click();
  await expect(page.getByText("Import finished")).toBeVisible({ timeout: 60_000 });
  const hint = await page.getByText(/Type the batch number/).innerText();
  const batchId = hint.match(/(\d+)/)?.[1];
  expect(batchId).toBeTruthy();
  await page.locator("#import-undo").fill(batchId || "");
  await page.getByRole("button", { name: "Undo this import" }).click();
  await expect(page.getByText("The import was undone. Grade promotions were kept.")).toBeVisible();
});

test("the public join page no longer shows club rules, and the form still asks for the three media types", async ({ page }) => {
  const token = process.env.SMOKE_JOIN_TOKEN;
  const rulesEmail = process.env.SMOKE_JOIN_RULES_EMAIL;
  const rulesCode = process.env.SMOKE_JOIN_RULES_CODE;
  test.skip(!token || !rulesEmail || !rulesCode, "Seed the smoke club before this run.");
  await signIn(page, process.env.SMOKE_USERNAME || "smoke-club");
  await page.goto("/en/dashboard/club/documents");
  await expect(page.getByRole("link", { name: "Documents" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Enrolments" })).toBeVisible();
  await expect(page.getByText("The app does not email the PDF.").first()).toBeVisible();
  await expect(
    page.getByText("No enrolment PDF has been generated yet.").or(page.getByRole("button", { name: "Download" })).first(),
  ).toBeVisible();
  await page.goto("/en/dashboard/club/settings?tab=onboarding");
  await page.getByRole("tab", { name: "Onboarding" }).click();
  await expect(page.getByRole("checkbox", { name: "Reusable join link" })).toBeChecked();
  await expect(page.getByText("Version 1")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Add version" })).toHaveCount(0);
  await expect(page.getByLabel("In force on")).toHaveCount(0);
  const publicLink = page.getByRole("checkbox", { name: "Reusable join link" });
  if (!(await publicLink.isChecked())) {
    await publicLink.check();
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByText("Onboarding settings saved.")).toBeVisible();
  }

  const joinUrl = await page.locator("#onboarding-join-url").first().inputValue();
  const browser = page.context().browser();
  if (!browser) throw new Error("The browser is not available.");
  const joinContext = await browser.newContext();
  const join = await joinContext.newPage();
  await join.goto(joinUrl);
  const raw = new URL(joinUrl).pathname.split("/join/")[1];
  const probe = await join.request.get(`http://127.0.0.1:8000/api/club-management/onboarding/public/${raw}/`);
  const probeBody = await probe.text();
  expect(probe.status(), probeBody).toBe(200);
  await expect(join.locator("body"), probeBody).toContainText("Confirm your email", { timeout: 20_000 });
  await expect(join.getByRole("link", { name: "Read the rules" })).toHaveCount(0);
  await join.route("**/onboarding/public/**/code/", async (route) => {
    if (route.request().method() === "POST" && !route.request().url().includes("/check/")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: "code_sent" }),
      });
      return;
    }
    await route.continue();
  });
  await join.getByLabel("Email").fill(rulesEmail);
  await join.getByRole("button", { name: "Send code" }).click();
  await join.getByLabel("Code").fill(rulesCode);
  await join.getByRole("button", { name: "Confirm code" }).click();
  await join.getByRole("button", { name: "Myself, 18 or over" }).click();
  await join.getByRole("button", { name: "English", exact: true }).click();
  await join.getByLabel("Last name", { exact: true }).fill("Keller");
  await join.getByLabel("First name", { exact: true }).fill("Lea");
  await join.getByLabel("Date of birth").fill("1971-10-02");
  await join.getByLabel("Sex").selectOption("F");
  await join.getByLabel("Nationality").selectOption("LU");
  await join.getByLabel("Social security country").selectOption("LU");
  await join.getByLabel("Social security number").fill("1971100213046");
  await join.getByLabel("Mobile").fill("621000000");
  await join.getByRole("button", { name: "Next", exact: true }).click();
  await join.getByLabel("Postal code").fill("1234");
  await join.getByLabel("City / locality").fill("Exampleville");
  await join.getByLabel("Street").fill("Rue des Exemples");
  await join.getByLabel("House number").fill("12");
  await join.getByRole("button", { name: "Next", exact: true }).click();
  await join.getByRole("button", { name: "Next", exact: true }).click();
  await choosePhotoChannels(join);
  await expect(join.getByRole("checkbox", { name: /Règlement d'ordre intérieur/ })).toHaveCount(0);
  await expect(join.getByText("This club has not published its rules yet.")).toHaveCount(0);
  await expect(join.getByText("Signing on a phone is not available right now. You can still sign in the box.")).toHaveCount(0);
  await joinContext.close();
});

test("an adult join in English and French stops when the signature is missing", async ({ page }) => {
  const token = process.env.SMOKE_JOIN_TOKEN;
  const code = process.env.SMOKE_JOIN_CODE;
  const email = process.env.SMOKE_JOIN_EMAIL;
  test.skip(!token || !code || !email, "Seed the smoke club before this run.");

  await page.goto(`/fr/join/${token}`);
  await expect(page.getByRole("heading", { name: "Confirmez votre adresse" })).toBeVisible();

  await page.route("**/onboarding/public/**", async (route) => {
    const url = route.request().url().split("?")[0];
    if (route.request().method() === "POST" && url.endsWith("/code/")) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ detail: "code_sent" }),
      });
      return;
    }
    await route.continue();
  });

  await page.goto(`/en/join/${token}`);
  await expect(page.getByRole("heading", { name: "Confirm your email" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send code" }).click();
  await page.getByLabel("Code").fill(code);
  await page.getByRole("button", { name: "Confirm code" }).click();
  await expect(page.getByRole("heading", { name: "Who is joining" })).toBeVisible();
  await page.getByRole("button", { name: "Myself, 18 or over" }).click();
  await page.getByRole("button", { name: "English", exact: true }).click();
  await page.getByLabel("Last name", { exact: true }).fill("Keller");
  await page.getByLabel("First name", { exact: true }).fill("Lea");
  await page.getByLabel("Date of birth").fill("1971-10-02");
  await page.getByLabel("Sex").selectOption("F");
  await page.getByLabel("Nationality").selectOption("LU");
  await page.getByLabel("Social security country").selectOption("LU");
  await page.getByLabel("Social security number").fill("1971100213046");
  await page.getByLabel("Mobile").fill("621000000");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByLabel("Postal code").fill("1234");
  await page.getByLabel("City / locality").fill("Exampleville");
  await page.getByLabel("Street").fill("Rue des Exemples");
  await page.getByLabel("House number").fill("12");
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByText("KELLER Lea")).toBeVisible();
  await choosePhotoChannels(page);
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(page.getByText("Draw your signature before sending.")).toBeVisible();
});

async function readAll(stream: NodeJS.ReadableStream) {
  const chunks: Buffer[] = [];
  for await (const chunk of stream) {
    chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
  }
  return chunks;
}

function pdfText(bytes: Buffer) {
  expect(bytes.subarray(0, 5).toString()).toBe("%PDF-");
  const file = `/tmp/smoke-pdf-${process.pid}.pdf`;
  writeFileSync(file, bytes);
  const python = process.env.SMOKE_PYTHON || "python3";
  const result = spawnSync(
    python,
    [
      "-c",
      "from pypdf import PdfReader\nimport sys\nprint('\\n'.join((page.extract_text() or '') for page in PdfReader(sys.argv[1]).pages))",
      file,
    ],
    { encoding: "utf8" },
  );
  if (result.status !== 0) {
    throw new Error(result.stderr || "Could not read the PDF");
  }
  return result.stdout;
}
