import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";

import ClubInvoicesPage from "@/app/[locale]/dashboard/club/invoices/page";
import { useClubFinanceAccess } from "@/components/club-admin/use-club-finance-access";
import { cancelClubInvoice, getClubInvoicesPage } from "@/lib/club-finance-api";
import { FinanceInvoice } from "@/lib/ltf-finance-api";
import { clearStaleLists } from "@/components/ui/use-stale-list";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  usePathname: () => "/en/dashboard/club/invoices",
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("@/components/club-admin/club-admin-layout", () => ({
  ClubAdminLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

jest.mock("@/components/club-admin/club-finance-tabs", () => ({
  ClubFinanceTabs: () => null,
}));

jest.mock("@/components/finance/finance-list-filters", () => ({
  FinanceListFilters: ({ status }: { status: ReactNode }) => <>{status}</>,
}));

jest.mock("@/components/club-selection-provider", () => ({
  useClubSelection: () => ({ selectedClubId: 3 }),
}));

jest.mock("@/components/club-admin/use-club-finance-access", () => ({
  useClubFinanceAccess: jest.fn(),
}));

jest.mock("@/lib/club-finance-api", () => ({
  getClubInvoicesPage: jest.fn(),
  createClubCheckoutSession: jest.fn(),
  cancelClubInvoice: jest.fn(),
}));

function invoice(id: number, status: string, ledger: "club" | "federation", outstanding = "40.00"): FinanceInvoice {
  return {
    id,
    invoice_number: `INV-2026-000${id}`,
    order: id + 10,
    club: 3,
    member: null,
    ledger,
    status,
    currency: "EUR",
    subtotal: "40.00",
    tax_total: "0.00",
    total: "40.00",
    outstanding,
    issued_at: "2026-12-08T11:00:00Z",
    paid_at: status === "paid" ? "2026-12-08T12:00:00Z" : null,
    created_at: "2026-12-08T11:00:00Z",
    updated_at: "2026-12-08T11:00:00Z",
  };
}

const issuedClub = invoice(1, "issued", "club");
const paidClub = invoice(2, "paid", "club", "0.00");
const draftClub = invoice(3, "draft", "club");
const voidClub = invoice(4, "void", "club", "0.00");
const issuedFederation = invoice(5, "issued", "federation");

function rowFor(number: string) {
  const cell = screen.getByText(number);
  const row = cell.closest("tr");
  if (!row) {
    throw new Error(`No row for ${number}`);
  }
  return row;
}

describe("club invoice list cancel", () => {
  let rows: FinanceInvoice[];

  beforeEach(() => {
    clearStaleLists();
    rows = [issuedClub, paidClub, draftClub, voidClub, issuedFederation].map((row) => ({ ...row }));
    jest.mocked(useClubFinanceAccess).mockReturnValue({
      canRecordPayments: true,
      mandateRole: "treasurer",
      isLoaded: true,
    });
    jest.mocked(getClubInvoicesPage).mockImplementation(async () => ({
      count: rows.length,
      next: null,
      previous: null,
      results: rows.map((row) => ({ ...row })),
    }));
    jest.mocked(cancelClubInvoice).mockImplementation(async (id: number) => {
      const current = rows.find((row) => row.id === id);
      if (!current) {
        throw new Error("missing");
      }
      const updated = { ...current, status: "void", outstanding: "0.00" };
      rows = rows.map((row) => (row.id === id ? updated : row));
      return updated;
    });
  });

  it("cancels a club invoice from the row menu and refreshes its status", async () => {
    render(<ClubInvoicesPage />);
    expect(await screen.findByText("INV-2026-0001")).toBeInTheDocument();

    fireEvent.click(within(rowFor("INV-2026-0001")).getByRole("button", { name: "rowActionsLabel" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "cancelInvoice" }));
    expect(screen.getByRole("heading", { name: "cancelInvoice" })).toBeInTheDocument();
    expect(screen.getByText("cancelInvoiceConfirm")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "cancelInvoice" }));
    expect(screen.getByText("cancelInvoiceReasonRequired")).toBeInTheDocument();
    expect(cancelClubInvoice).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("cancelInvoiceReason"), { target: { value: "The family left" } });
    fireEvent.click(screen.getByRole("button", { name: "cancelInvoice" }));
    await waitFor(() => expect(cancelClubInvoice).toHaveBeenCalledWith(1, { reason: "The family left" }));
    expect(await screen.findByText("cancelInvoiceDone")).toBeInTheDocument();
    expect(within(rowFor("INV-2026-0001")).getByText("statusVoid")).toBeInTheDocument();
  });

  it("shows the same payment error and hides cancel where the detail panel would", async () => {
    jest.mocked(cancelClubInvoice).mockRejectedValue(new Error("invoice_has_payments"));
    render(<ClubInvoicesPage />);
    expect(await screen.findByText("INV-2026-0002")).toBeInTheDocument();

    fireEvent.click(within(rowFor("INV-2026-0002")).getByRole("button", { name: "rowActionsLabel" }));
    expect(screen.getByRole("menuitem", { name: "cancelInvoice" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("menuitem", { name: "cancelInvoice" }));
    fireEvent.change(screen.getByLabelText("cancelInvoiceReason"), { target: { value: "Already paid" } });
    fireEvent.click(screen.getByRole("button", { name: "cancelInvoice" }));
    expect(await screen.findByText("invoiceHasPayments")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "modalClose" }));
    for (const number of ["INV-2026-0003", "INV-2026-0004", "INV-2026-0005"]) {
      const menu = within(rowFor(number)).queryByRole("button", { name: "rowActionsLabel" });
      if (!menu) {
        continue;
      }
      fireEvent.click(menu);
      expect(screen.queryByRole("menuitem", { name: "cancelInvoice" })).not.toBeInTheDocument();
      fireEvent.click(menu);
    }
  });

  it("hides cancel when the desk cannot record payments", async () => {
    jest.mocked(useClubFinanceAccess).mockReturnValue({
      canRecordPayments: false,
      mandateRole: null,
      isLoaded: true,
    });
    render(<ClubInvoicesPage />);
    expect(await screen.findByText("INV-2026-0001")).toBeInTheDocument();
    fireEvent.click(within(rowFor("INV-2026-0001")).getByRole("button", { name: "rowActionsLabel" }));
    expect(screen.queryByRole("menuitem", { name: "cancelInvoice" })).not.toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "invoicePdfLabel" })).toBeInTheDocument();
  });
});
