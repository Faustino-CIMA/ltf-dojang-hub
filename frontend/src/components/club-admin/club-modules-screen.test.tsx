import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { ClubModulesScreen } from "@/components/club-admin/club-modules-screen";

const catalog = {
  club_id: 4,
  active_member_count: 1,
  subscription_months: 12,
  offers: [
    {
      kind: "module" as const,
      key: "club_management",
      module_id: "club_management",
      bundle_id: null,
      name: "Club management",
      module_ids: ["club_management"],
      module_names: ["Club management"],
      amount: "2.00",
      estimated_amount: "20.00",
      currency: "EUR",
      pricing_type: "per_active_member" as const,
      minimum_amount: "20.00",
      maximum_amount: null,
      active_member_count: 1,
      state: "available" as const,
      ends_at: null,
      invoice_id: null,
      invoice_number: null,
      comparison: null,
    },
    {
      kind: "module" as const,
      key: "competition",
      module_id: "competition",
      bundle_id: null,
      name: "Competition",
      module_ids: ["competition"],
      module_names: ["Competition"],
      amount: "40.00",
      estimated_amount: "40.00",
      currency: "EUR",
      pricing_type: "flat" as const,
      minimum_amount: null,
      maximum_amount: null,
      active_member_count: null,
      state: "switched_off" as const,
      switched_off: true,
      switched_off_reason: "Closed for the season",
      switched_off_at: "2026-12-02",
      ends_at: "2027-12-14",
      invoice_id: null,
      invoice_number: null,
      comparison: null,
    },
    {
      kind: "module" as const,
      key: "event_calendar",
      module_id: "event_calendar",
      bundle_id: null,
      name: "Event calendar",
      module_ids: ["event_calendar"],
      module_names: ["Event calendar"],
      amount: "40.00",
      estimated_amount: "40.00",
      currency: "EUR",
      pricing_type: "flat" as const,
      minimum_amount: null,
      maximum_amount: null,
      active_member_count: null,
      state: "open_invoice" as const,
      ends_at: null,
      invoice_id: 9,
      invoice_number: "2026-0009",
      comparison: null,
    },
  ],
  counters: [
    {
      purchase_id: 8,
      name: "Club management",
      module_ids: ["club_management"],
      ends_at: "2027-01-14",
      days_left: 30,
      active_member_count: 1,
      unit_amount: "2.00",
      minimum_amount: "20.00",
      pricing_type: "per_active_member",
      next_amount: "20.00",
      currency: "EUR",
      can_renew: true,
      invoice_id: null,
      invoice_number: null,
      access: "active" as const,
    },
  ],
};

jest.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string, values?: Record<string, string>) =>
    values ? `${key}:${JSON.stringify(values)}` : key,
}));

jest.mock("@/components/club-selection-provider", () => ({
  useClubSelection: () => ({ selectedClubId: 4, clubs: [], setSelectedClubId: jest.fn() }),
}));

jest.mock("@/lib/ltf-finance-api", () => ({
  getModuleOrderCatalog: jest.fn(async () => catalog),
  renewModulePurchase: jest.fn(),
  createModuleOrder: jest.fn(async () => ({
    invoice_id: 12,
    invoice_number: "2026-0012",
    order_id: 30,
    total: "20.00",
    currency: "EUR",
    lines: [],
    notices: [],
  })),
}));

jest.mock("@/lib/club-finance-api", () => ({
  createClubCheckoutSession: jest.fn(),
}));

describe("Club modules screen", () => {
  it("shows the live price, an active module, and an open invoice instead of a second order", async () => {
    render(<ClubModulesScreen />);
    expect((await screen.findAllByText("Club management")).length).toBeGreaterThan(0);
    expect(screen.getByText(/moduleOrderYouPay/)).toHaveTextContent("20.00");
    expect(screen.getByText(/moduleRenewToday/)).toHaveTextContent("20.00");
    expect(screen.getByRole("button", { name: "moduleRenewAction" })).toBeInTheDocument();
    expect(screen.getAllByText(/moduleOrderMinimum/).length).toBeGreaterThan(0);
    expect(screen.getByText("moduleSwitchedOff")).toBeInTheDocument();
    expect(screen.queryByText(/moduleOrderUntil/)).not.toBeInTheDocument();
    const openInvoice = screen.getByRole("link", { name: /moduleOrderOpenInvoice/ });
    expect(openInvoice).toHaveAttribute("href", "/en/dashboard/club/invoices/9");
    expect(screen.getAllByRole("button", { name: "moduleOrderAction" })).toHaveLength(1);
  });

  it("orders one module and then offers the same pay actions as an invoice", async () => {
    const { createModuleOrder } = jest.requireMock("@/lib/ltf-finance-api") as {
      createModuleOrder: jest.Mock;
    };
    render(<ClubModulesScreen />);
    fireEvent.click(await screen.findByRole("button", { name: "moduleOrderAction" }));
    fireEvent.click(screen.getAllByRole("button", { name: "moduleOrderAction" })[1]);
    await waitFor(() =>
      expect(createModuleOrder).toHaveBeenCalledWith(4, { modules: ["club_management"], bundles: [] }),
    );
    expect(await screen.findByRole("button", { name: "payNow" })).toHaveAttribute("data-variant", "primary");
    expect(screen.getByText("moduleOrderBankTransfer")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "2026-0012" })).toHaveAttribute("href", "/en/dashboard/club/invoices/12");
  });
});
