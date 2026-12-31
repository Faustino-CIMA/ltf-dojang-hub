import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";

import LtfFinanceCreditNotesPage from "@/app/[locale]/dashboard/ltf-finance/credit-notes/page";
import { getCreditNotesPage } from "@/lib/credit-notes-api";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("@/components/ltf-finance/ltf-finance-layout", () => ({
  LtfFinanceLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

jest.mock("@/components/club-selection-provider", () => ({
  useClubSelection: () => ({ selectedClubId: null }),
}));

jest.mock("@/components/finance/finance-list-filters", () => ({
  FinanceListFilters: ({ status }: { status: ReactNode }) => <>{status}</>,
}));

jest.mock("@/lib/credit-notes-api", () => ({
  getCreditNotesPage: jest.fn(),
  downloadCreditNotesCsv: jest.fn(),
}));

jest.mock("@/lib/invoice-pdf", () => ({
  downloadCreditNotePdf: jest.fn(),
}));

const note = {
  id: 4,
  credit_number: "CN-2026-0004",
  created_at: "2026-12-09T11:00:00Z",
  club_id: 3,
  club_name: "Example Dojang",
  invoice_id: 10,
  invoice_number: "INV-2026-0010",
  members_summary: "KELLER Lea",
  amount: "30.00",
  currency: "EUR",
  reason: "Cancelled line",
  refund_status: "refund_due" as const,
  refunded_amount: "0.00",
  has_pdf: true,
  cancellation_request_id: 2,
};

describe("LTF Finance credit notes list", () => {
  beforeEach(() => {
    jest.mocked(getCreditNotesPage).mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [note],
    });
  });

  it("searches, filters refunds, and links invoice and cancellation request", async () => {
    render(<LtfFinanceCreditNotesPage />);
    expect(await screen.findByText("CN-2026-0004")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "INV-2026-0010" })).toHaveAttribute(
      "href",
      "/en/dashboard/ltf-finance/invoices/10",
    );
    expect(screen.getByRole("link", { name: "creditNotesOpenRequest" })).toHaveAttribute(
      "href",
      "/en/dashboard/ltf-finance/license-cancellations/2",
    );

    fireEvent.change(screen.getByLabelText("searchCreditNotesPlaceholder"), {
      target: { value: "KELLER" },
    });
    await waitFor(() => {
      expect(getCreditNotesPage).toHaveBeenCalledWith(
        "finance",
        expect.objectContaining({ q: "KELLER" }),
      );
    });

    fireEvent.click(screen.getByRole("radio", { name: /creditNoteRefundDue/ }));
    await waitFor(() => {
      expect(getCreditNotesPage).toHaveBeenCalledWith(
        "finance",
        expect.objectContaining({ refundStatus: "refund_due" }),
      );
    });
  });
});
