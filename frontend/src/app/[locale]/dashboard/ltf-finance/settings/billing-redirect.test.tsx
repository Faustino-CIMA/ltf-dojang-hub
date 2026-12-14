import { redirect } from "next/navigation";

import LtfFinanceSettingsPage from "@/app/[locale]/dashboard/ltf-finance/settings/page";

jest.mock("next/navigation", () => ({
  redirect: jest.fn((url: string) => {
    throw new Error(`REDIRECT:${url}`);
  }),
}));

jest.mock("@/app/[locale]/dashboard/ltf-finance/settings/settings-screen", () => ({
  __esModule: true,
  default: () => null,
}));

describe("Finance settings billing redirect", () => {
  it("sends the old billing tab to Bill clubs and keeps the locale", async () => {
    await expect(
      LtfFinanceSettingsPage({
        params: Promise.resolve({ locale: "fr" }),
        searchParams: Promise.resolve({ tab: "billing" }),
      }),
    ).rejects.toThrow("REDIRECT:/fr/dashboard/ltf-finance/club-billing");
    expect(redirect).toHaveBeenCalledWith("/fr/dashboard/ltf-finance/club-billing");
  });
});
