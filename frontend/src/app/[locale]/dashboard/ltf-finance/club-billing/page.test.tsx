import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import ClubBillingPage from "@/app/[locale]/dashboard/ltf-finance/club-billing/page";
import { getClubs, updateClub } from "@/lib/club-admin-api";
import {
  deleteClubFeeBillingSchedule,
  getClubFeeBillingSchedules,
  getClubFeeTypes,
  previewClubFeeBilling,
  updateClubFeeBillingSchedule,
} from "@/lib/ltf-finance-api";
import { getRoleNavDefs } from "@/lib/role-nav";

const mockBillingStatus = jest.fn(async (year: number) => ({
  year,
  charges: [] as Array<Record<string, unknown>>,
}));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace: jest.fn(), push: jest.fn() }),
  usePathname: () => "/en/dashboard/ltf-finance/club-billing",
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
  getClubs: jest.fn(async () => []),
  updateClub: jest.fn(),
}));

jest.mock("@/lib/ltf-finance-api", () => ({
  getClubFeeTypes: jest.fn(async () => []),
  getClubFeeBillingSchedules: jest.fn(async () => []),
  getClubFeeBillingStatus: (year: number) => mockBillingStatus(year),
  createClubFeeBilling: jest.fn(),
  previewClubFeeBilling: jest.fn(),
  updateClubFeeBillingSchedule: jest.fn(),
  deleteClubFeeBillingSchedule: jest.fn(),
}));

describe("Bill clubs page", () => {
  beforeEach(() => {
    mockBillingStatus.mockReset();
    mockBillingStatus.mockImplementation(async (year: number) => ({ year, charges: [] }));
    (getClubs as jest.Mock).mockResolvedValue([]);
    (getClubFeeTypes as jest.Mock).mockResolvedValue([]);
    (getClubFeeBillingSchedules as jest.Mock).mockResolvedValue([]);
  });

  it("keeps manual invoice as the fallback after the module list", () => {
    const ids = getRoleNavDefs("ltf_finance").map((item) => item.id);
    expect(ids[ids.indexOf("orders") + 1]).toBe("modules");
    expect(ids[ids.indexOf("modules") + 1]).toBe("invoices");
    expect(ids[ids.indexOf("invoices") + 1]).toBe("club-billing");
    const entry = getRoleNavDefs("ltf_finance").find((item) => item.id === "club-billing");
    expect(entry?.labelKey).toBe("navManualInvoice");
    expect(entry?.href("de")).toBe("/de/dashboard/ltf-finance/club-billing");
  });

  it("shows Bill clubs and loads charges only for a four-digit year", async () => {
    render(<ClubBillingPage />);
    expect(await screen.findByRole("heading", { name: "navManualInvoice" })).toBeInTheDocument();
    expect(screen.getByText("billClubsFeesSelected")).toBeInTheDocument();
    expect(screen.getAllByText("clubFeeBillingRecurringLabel")).toHaveLength(1);
    expect(screen.queryByText("clubFeeAlreadyBilledTitle")).not.toBeInTheDocument();
    expect(screen.queryByText("clubFeeBillingFeeSelected")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "billClubsClubsSection" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "billClubsEditClubs" })).not.toBeInTheDocument();
    expect(
      screen.getAllByRole("link").some((link) => /\/dashboard\/ltf(\/|$)/.test(link.getAttribute("href") ?? "")),
    ).toBe(false);
    expect(screen.getByRole("button", { name: "billClubsClubStatus" })).toHaveAttribute("data-variant", "outline");
    expect(screen.getByRole("button", { name: "moduleOrderFinanceTitle" })).toHaveAttribute("data-variant", "outline");
    expect(screen.getByRole("button", { name: "billClubsReviewAndBill" })).toHaveAttribute("data-variant", "primary");
    expect(screen.getByText("manualInvoiceSubtitle")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "navManualInvoice" })).toHaveAttribute(
      "href",
      "/en/dashboard/ltf-finance/club-billing",
    );
    expect(screen.getByRole("link", { name: "modulesOpenMonitor" })).toHaveAttribute(
      "href",
      "/en/dashboard/ltf-finance/modules",
    );
    await waitFor(() => expect(mockBillingStatus).toHaveBeenCalledWith(new Date().getFullYear()));
    const callsAfterReadyYear = mockBillingStatus.mock.calls.length;
    fireEvent.change(screen.getByLabelText("clubFeeBillingYearLabel"), { target: { value: "20" } });
    expect(mockBillingStatus).toHaveBeenCalledTimes(callsAfterReadyYear);
    fireEvent.change(screen.getByLabelText("clubFeeBillingYearLabel"), { target: { value: "2025" } });
    await waitFor(() => expect(mockBillingStatus).toHaveBeenCalledWith(2025));
  });

  it("reviews the preview and confirms before creating invoices", async () => {
    (getClubFeeTypes as jest.Mock).mockResolvedValue([
      {
        id: 4,
        name: "Affiliation",
        code: "affiliation",
        description: "",
        cadence: "annual",
        year: null,
        is_active: true,
        current_amount: "100.00",
        current_currency: "EUR",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ]);
    (previewClubFeeBilling as jest.Mock).mockResolvedValue({
      invoices: [
        {
          club_id: 1,
          club_name: "Example Dojang",
          currency: "EUR",
          amount: "100.00",
          fees: [{ fee_type_id: 4, fee_name: "Affiliation", description: "Affiliation 2026", amount: "100.00" }],
        },
      ],
      invoice_count: 1,
      total: "100.00",
      currency: "EUR",
      skipped: [{ club_id: 2, club_name: "Closed Dojang", fee_type_id: null, fee_name: "", reason: "inactive", invoice_number: "" }],
      void_count: 2,
      voids: [],
      email_count: 1,
      billed_on: "2026-12-14",
      period_year: 2026,
    });
    render(<ClubBillingPage />);
    fireEvent.click(await screen.findByRole("checkbox", { name: /Affiliation/ }));
    fireEvent.click(screen.getByRole("button", { name: "billClubsReviewAndBill" }));
    expect(await screen.findByText("billClubsPreviewSummary")).toBeInTheDocument();
    expect(screen.getByText("Example Dojang")).toBeInTheDocument();
    expect(screen.getByText("Closed Dojang")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "billClubsReviewAndBill" }));
    expect(await screen.findByRole("heading", { name: "billClubsConfirmTitle" })).toBeInTheDocument();
    expect(screen.getByText("billClubsVoidWarning")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "clubFeeBillingSubmit" })).toHaveAttribute("data-variant", "primary");
  });

  it("links a billed invoice and leaves inactive clubs unchecked", async () => {
    mockBillingStatus.mockImplementation(async (year: number) => ({
      year,
      charges: [
        {
          club_id: 1,
          club_name: "Example Dojang",
          fee_type_id: 4,
          fee_name: "Affiliation",
          invoice_id: 9,
          invoice_number: "2026-0009",
          invoice_status: "issued",
          period_year: year,
        },
      ],
    }));
    (getClubs as jest.Mock).mockResolvedValue([
      { id: 1, name: "Example Dojang", is_active: true },
      { id: 2, name: "Closed Dojang", is_active: false },
    ]);
    render(<ClubBillingPage />);
    const invoice = await screen.findByRole("link", { name: "2026-0009" });
    expect(invoice).toHaveAttribute("href", "/en/dashboard/ltf-finance/invoices/9");
    expect(screen.getByText("clubFeeInvoiceIssued")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: "clubFeeBillingPickClubs" }));
    expect(screen.getByRole("checkbox", { name: /Closed Dojang/ })).toBeDisabled();
    expect(screen.getByText("clubStatusInactive")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "billClubsClubStatus" }));
    const switches = await screen.findAllByRole("switch");
    fireEvent.click(switches[1]);
    await waitFor(() => expect(updateClub).toHaveBeenCalledWith(2, { is_active: true }));
  });

  it("pauses and deletes a recurring schedule from the row menu", async () => {
    (getClubFeeBillingSchedules as jest.Mock).mockResolvedValue([
      {
        id: 3,
        fee_type: 4,
        fee_type_name: "Affiliation",
        recurrence: "annual",
        next_run_on: "2027-01-01",
        end_on: null,
        last_run_on: null,
        all_active_clubs: true,
        is_active: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ]);
    render(<ClubBillingPage />);
    fireEvent.click(await screen.findByRole("button", { name: "rowActionsLabel" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "clubFeeSchedulePause" }));
    await waitFor(() => expect(updateClubFeeBillingSchedule).toHaveBeenCalledWith(3, { is_active: false }));
    fireEvent.click(screen.getByRole("button", { name: "rowActionsLabel" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "clubFeeScheduleDelete" }));
    expect(await screen.findByText("clubFeeScheduleDeleteConfirm")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("menuitem", { name: "clubFeeScheduleDelete" }));
    await waitFor(() => expect(deleteClubFeeBillingSchedule).toHaveBeenCalledWith(3));
  });
});
