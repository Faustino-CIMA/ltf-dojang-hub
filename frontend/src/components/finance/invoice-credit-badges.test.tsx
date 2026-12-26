import { render, screen } from "@testing-library/react";

import { InvoiceCreditBadges } from "@/components/finance/invoice-credit-badges";
import { FinanceInvoice } from "@/lib/ltf-finance-api";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
}));

function invoice(overrides: Partial<FinanceInvoice> = {}): FinanceInvoice {
  return {
    id: 4,
    invoice_number: "INV-2026-0001",
    order: 8,
    club: 1,
    member: 2,
    status: "paid",
    currency: "EUR",
    subtotal: "120.00",
    tax_total: "0.00",
    total: "120.00",
    credited_total: "0.00",
    refund_due: "0.00",
    credit_note_count: 0,
    issued_at: "2026-12-08T11:00:00Z",
    paid_at: "2026-12-08T12:00:00Z",
    created_at: "2026-12-08T11:00:00Z",
    updated_at: "2026-12-08T11:00:00Z",
    ...overrides,
  };
}

describe("InvoiceCreditBadges", () => {
  it("hides badges on an invoice without a credit note", () => {
    const { container } = render(<InvoiceCreditBadges invoice={invoice()} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows a credit note badge and a refund due badge", () => {
    render(
      <InvoiceCreditBadges
        invoice={invoice({
          credit_note_count: 1,
          credited_total: "50.00",
          refund_due: "50.00",
        })}
      />,
    );
    expect(screen.getByText("invoiceCreditNoteAmountBadge 50.00 EUR")).toBeInTheDocument();
    expect(screen.getByText("invoiceRefundDueBadge 50.00 EUR")).toBeInTheDocument();
  });
});
