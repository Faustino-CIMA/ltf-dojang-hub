import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";

import { listBillingReminders } from "@/lib/clubmgmt-api";

import { FeePendingSection } from "./fee-pending-section";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  listBillingReminders: jest.fn(),
  updateBillingReminder: jest.fn(),
}));

const list = listBillingReminders as jest.Mock;

describe("FeePendingSection", () => {
  it("shows a pending reminder with assign and dismiss", async () => {
    list.mockResolvedValue([
      { id: 3, name: "Keller Lea", due_on: "2026-12-20", status: "pending", due: false, member_ids: [1] },
    ]);
    render(<FeePendingSection clubId={2} />);
    expect(await screen.findByRole("heading", { name: "feePendingTitle" })).toBeInTheDocument();
    expect(screen.getByText("Keller Lea")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "feePendingAssign" })).toHaveAttribute("href", "/en/dashboard/club/billing");
    expect(screen.getByRole("button", { name: "feePendingDismiss" })).toBeInTheDocument();
  });
});
