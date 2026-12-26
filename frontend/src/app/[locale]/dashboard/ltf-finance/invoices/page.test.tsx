import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";

import LtfFinanceInvoicesPage from "@/app/[locale]/dashboard/ltf-finance/invoices/page";
import { getFinanceInvoiceTotals, getFinanceInvoicesPage } from "@/lib/ltf-finance-api";
import { clearStaleLists } from "@/components/ui/use-stale-list";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("@/components/ltf-finance/ltf-finance-layout", () => ({
  LtfFinanceLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

jest.mock("@/components/club-selection-provider", () => ({
  useClubSelection: () => ({ selectedClubId: null }),
}));

jest.mock("@/components/finance/finance-list-filters", () => ({
  FinanceListFilters: ({ status, credit }: { status: ReactNode; credit?: ReactNode }) => (
    <>
      {status}
      {credit}
    </>
  ),
}));

jest.mock("@/lib/ltf-finance-api", () => ({
  getFinanceInvoicesPage: jest.fn(),
  getFinanceInvoiceTotals: jest.fn(),
}));

const credited = {
  id: 2,
  invoice_number: "INV-2026-0002",
  order: 12,
  club: 3,
  club_name: "Example Dojang",
  member: null,
  status: "paid",
  currency: "EUR",
  subtotal: "120.00",
  tax_total: "0.00",
  total: "120.00",
  outstanding: "0.00",
  credited_total: "50.00",
  refund_due: "50.00",
  credit_note_count: 1,
  issued_at: "2026-12-08T11:00:00Z",
  paid_at: "2026-12-08T12:00:00Z",
  created_at: "2026-12-08T11:00:00Z",
  updated_at: "2026-12-08T11:00:00Z",
};

const plain = {
  ...credited,
  id: 1,
  invoice_number: "INV-2026-0001",
  credited_total: "0.00",
  refund_due: "0.00",
  credit_note_count: 0,
};

describe("LTF Finance invoices list credit notes", () => {
  beforeEach(() => {
    clearStaleLists();
    jest.mocked(getFinanceInvoiceTotals).mockResolvedValue({
      outstanding_amount: "0.00",
      currency: "EUR",
    });
    jest.mocked(getFinanceInvoicesPage).mockImplementation(async (params) => {
      const rows = params.credit === "refund_due" ? [credited] : [plain, credited];
      return { count: rows.length, next: null, previous: null, results: rows };
    });
  });

  it("marks a credited invoice and can filter to refunds still due", async () => {
    render(<LtfFinanceInvoicesPage />);
    expect(await screen.findByText("INV-2026-0002")).toBeInTheDocument();
    const creditedRow = screen.getByText("INV-2026-0002").closest("tr");
    expect(creditedRow).not.toBeNull();
    expect(within(creditedRow as HTMLElement).getByText("invoiceCreditNoteAmountBadge 50.00 EUR")).toBeInTheDocument();
    expect(within(creditedRow as HTMLElement).getByText("invoiceRefundDueBadge 50.00 EUR")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("radio", { name: /invoicesRefundDueFilter/ }));
    await waitFor(() =>
      expect(getFinanceInvoicesPage).toHaveBeenCalledWith(
        expect.objectContaining({ credit: "refund_due" }),
        expect.anything(),
      ),
    );
  });
});
