import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import ModuleMonitorPage from "@/app/[locale]/dashboard/ltf-finance/modules/page";
import { getClubs } from "@/lib/club-admin-api";
import { getModuleMonitor, markModuleInvoicePaid } from "@/lib/ltf-finance-api";
import { getRoleNavDefs } from "@/lib/role-nav";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace: jest.fn(), push: jest.fn() }),
  usePathname: () => "/en/dashboard/ltf-finance/modules",
  useSearchParams: () => ({ get: () => null, toString: () => "" }),
}));

jest.mock("@/lib/api", () => ({
  apiRequest: jest.fn(async () => ({ role: "ltf_finance", desks: [{ desk: "ltf_finance" }] })),
  API_URL: "http://localhost:8000",
}));

jest.mock("next-intl", () => {
  const translate = (key: string) => key;
  return {
    useLocale: () => "en",
    useTranslations: () => translate,
  };
});

jest.mock("@/components/club-selection-provider", () => {
  const actual = jest.requireActual("@/components/club-selection-provider");
  return {
    ...actual,
    useClubSelection: () => ({ selectedClubId: null, clubs: [], setSelectedClubId: jest.fn() }),
  };
});

jest.mock("@/lib/club-admin-api", () => ({
  getClubs: jest.fn(async () => [{ id: 4, name: "Example Dojang" }]),
}));

jest.mock("@/lib/ltf-finance-api", () => ({
  getModuleMonitor: jest.fn(),
  markModuleInvoicePaid: jest.fn(async () => ({ invoice_id: 15, status: "paid" })),
  grantModule: jest.fn(),
  cancelOrRefundModuleInvoice: jest.fn(),
}));

const sample = {
  counts: { active: 2, renewing: 1, grace: 0, readonly: 0, unpaid: 1 },
  rows: [
    {
      purchase_id: 9,
      club_id: 4,
      club_name: "Example Dojang",
      name: "Club management",
      module_ids: ["club_management"],
      status: "renewal_window",
      ends_at: "2026-12-31",
      days_left: 12,
      next_amount: "80.00",
      unit_amount: "4.00",
      minimum_amount: "80.00",
      currency: "EUR",
      invoice_id: 15,
      invoice_number: "2026-0015",
      invoice_age_days: 4,
      invoice_status: "issued",
      refund_invoice_id: null,
      refund_invoice_number: null,
    },
  ],
};

describe("Module monitor", () => {
  beforeEach(() => {
    (getModuleMonitor as jest.Mock).mockResolvedValue(sample);
    (getClubs as jest.Mock).mockResolvedValue([{ id: 4, name: "Example Dojang" }]);
  });

  it("is the finance entry between orders and invoices", () => {
    const ids = getRoleNavDefs("ltf_finance").map((item) => item.id);
    expect(ids[ids.indexOf("orders") + 1]).toBe("modules");
    const entry = getRoleNavDefs("ltf_finance").find((item) => item.id === "modules");
    expect(entry?.href("fr")).toBe("/fr/dashboard/ltf-finance/modules");
  });

  it("shows counts, the club row, and an empty state", async () => {
    const { unmount } = render(<ModuleMonitorPage />);
    expect(await screen.findByText("Example Dojang")).toBeInTheDocument();
    expect(screen.getByText("modulesCountRenewing")).toBeInTheDocument();
    expect(screen.getByText("modulesCountUnpaid")).toBeInTheDocument();
    expect(screen.getByText("modulesStatusRenewal")).toBeInTheDocument();
    expect(screen.getByText("31.12.2026")).toBeInTheDocument();
    expect(screen.getByText("80.00 EUR")).toBeInTheDocument();
    expect(screen.getByText(/2026-0015/)).toBeInTheDocument();
    expect(
      screen.getAllByRole("link").some((link) => /\/dashboard\/ltf(\/|$)/.test(link.getAttribute("href") ?? "")),
    ).toBe(false);
    unmount();

    (getModuleMonitor as jest.Mock).mockResolvedValue({
      counts: { active: 0, renewing: 0, grace: 0, readonly: 0, unpaid: 0 },
      rows: [],
    });
    render(<ModuleMonitorPage />);
    expect(await screen.findByText("modulesEmptyTitle")).toBeInTheDocument();
    expect(screen.getByText("modulesEmptyBody")).toBeInTheDocument();
  });

  it("confirms a bank transfer from the row menu", async () => {
    render(<ModuleMonitorPage />);
    expect(await screen.findByText("Example Dojang")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "rowActionsLabel" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "modulesMarkPaid" }));
    expect(await screen.findByRole("heading", { name: "modulesMarkPaidTitle" })).toBeInTheDocument();
    expect(screen.getByText("modulesMarkPaidBody")).toBeInTheDocument();
    const confirm = screen.getByRole("button", { name: "modulesConfirm" });
    expect(confirm).toHaveAttribute("data-variant", "outline");
    fireEvent.change(screen.getByLabelText(/modulesReasonLabel/), { target: { value: "Bank transfer arrived." } });
    expect(screen.getByRole("button", { name: "modulesConfirm" })).toHaveAttribute("data-variant", "primary");
    fireEvent.click(screen.getByRole("button", { name: "modulesConfirm" }));
    await waitFor(() =>
      expect(markModuleInvoicePaid).toHaveBeenCalledWith(15, "Bank transfer arrived."),
    );
  });
});
