import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { InvoiceCollectionsPanel } from "@/components/finance/invoice-collections-panel";
import { FinanceInvoice } from "@/lib/ltf-finance-api";
import { openCreditNotePdf } from "@/lib/invoice-pdf";

jest.mock("@/lib/invoice-pdf", () => ({
  openCreditNotePdf: jest.fn().mockResolvedValue(undefined),
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

function invoice(status: string, paid = "0.00"): FinanceInvoice {
  return {
    id: 4,
    invoice_number: "INV-2026-0001",
    order: 8,
    club: 1,
    member: 2,
    status,
    currency: "EUR",
    subtotal: "120.00",
    tax_total: "0.00",
    total: "120.00",
    credited_total: "0.00",
    paid_total: paid,
    outstanding: paid === "0.00" ? "120.00" : "80.00",
    credit_notes: [],
    issued_at: "2026-12-08T11:00:00Z",
    paid_at: null,
    created_at: "2026-12-08T11:00:00Z",
    updated_at: "2026-12-08T11:00:00Z",
  };
}

describe("InvoiceCollectionsPanel cancel", () => {
  it("asks for a reason and cancels an unpaid issued invoice", async () => {
    const onCancel = jest.fn().mockResolvedValue(invoice("void"));
    const onUpdated = jest.fn();
    render(
      <InvoiceCollectionsPanel
        invoice={invoice("issued")}
        canMutate
        onUpdated={onUpdated}
        onCredit={jest.fn()}
        onCancel={onCancel}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.getByText("cancelInvoiceConfirm")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "cancelInvoice" }));
    expect(screen.getByText("cancelInvoiceReasonRequired")).toBeInTheDocument();
    expect(onCancel).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("cancelInvoiceReason"), { target: { value: "The family left" } });
    fireEvent.click(screen.getByRole("button", { name: "cancelInvoice" }));
    await waitFor(() => expect(onCancel).toHaveBeenCalledWith({ reason: "The family left" }));
    expect(await screen.findByText("cancelInvoiceDone")).toBeInTheDocument();
  });

  it("downloads the stored credit note", () => {
    const row = invoice("issued");
    row.credit_notes = [
      {
        id: 9,
        credit_number: "CN-2026-0001",
        amount: "120.00",
        reason: "The family left",
        created_at: "2026-12-08T11:00:00Z",
        has_pdf: true,
      },
    ];
    render(
      <InvoiceCollectionsPanel
        invoice={row}
        canMutate
        onUpdated={jest.fn()}
        onCredit={jest.fn()}
        onCancel={jest.fn()}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.getByText("08.12.2026")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "downloadCreditNote" }));
    expect(openCreditNotePdf).toHaveBeenCalledWith(4, 9);
  });

  it("shows a refund when money is still to return and hides the actions otherwise", () => {
    const due = invoice("paid");
    due.refund_due = "120.00";
    due.outstanding = "0.00";
    const { rerender } = render(
      <InvoiceCollectionsPanel
        invoice={due}
        canMutate
        onUpdated={jest.fn()}
        onCredit={jest.fn()}
        onCancel={jest.fn()}
        onRefund={jest.fn()}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.getByText("refundDueLabel: 120.00 EUR")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "refundRecord" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "paymentMethodCard" })).toBeInTheDocument();
    const partial = invoice("paid");
    partial.refund_due = "40.00";
    partial.outstanding = "0.00";
    rerender(
      <InvoiceCollectionsPanel
        invoice={partial}
        canMutate
        onUpdated={jest.fn()}
        onCredit={jest.fn()}
        onCancel={jest.fn()}
        onRefund={jest.fn()}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.getByText("refundDueLabel: 40.00 EUR")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "refundRecord" })).toBeInTheDocument();
    rerender(
      <InvoiceCollectionsPanel
        invoice={invoice("issued")}
        canMutate={false}
        onUpdated={jest.fn()}
        onCredit={jest.fn()}
        onCancel={jest.fn()}
        onRefund={jest.fn()}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.queryByRole("button", { name: "cancelInvoice" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "refundRecord" })).not.toBeInTheDocument();
  });
});
