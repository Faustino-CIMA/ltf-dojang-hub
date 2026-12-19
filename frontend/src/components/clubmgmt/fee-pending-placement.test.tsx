import { readFileSync } from "node:fs";
import { join } from "node:path";

const root = join(__dirname, "../..");

function source(relative: string) {
  return readFileSync(join(root, relative), "utf8");
}

describe("Fee pending placement", () => {
  it("keeps the panel on billing and off members and the club overview", () => {
    expect(source("app/[locale]/dashboard/club/billing/page.tsx")).toContain("FeePendingSection");
    expect(source("app/[locale]/dashboard/club/members/page.tsx")).not.toContain("FeePendingSection");
    expect(source("app/[locale]/dashboard/club/page.tsx")).not.toContain("FeePendingSection");
    expect(source("app/[locale]/dashboard/club/page.tsx")).not.toContain("fee-pending");
    expect(source("app/[locale]/dashboard/club/page.tsx")).not.toContain("welcomeFeePending");
  });
});
