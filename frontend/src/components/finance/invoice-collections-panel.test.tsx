import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { InvoiceCollectionsPanel } from "@/components/finance/invoice-collections-panel";
import { FinanceInvoice } from "@/lib/ltf-finance-api";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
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

  it("hides cancel when the invoice has a payment or the officer cannot change the books", () => {
    const { rerender } = render(
      <InvoiceCollectionsPanel
        invoice={invoice("issued", "40.00")}
        canMutate
        onUpdated={jest.fn()}
        onCredit={jest.fn()}
        onCancel={jest.fn()}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.queryByRole("button", { name: "cancelInvoice" })).not.toBeInTheDocument();
    rerender(
      <InvoiceCollectionsPanel
        invoice={invoice("issued")}
        canMutate={false}
        onUpdated={jest.fn()}
        onCredit={jest.fn()}
        onCancel={jest.fn()}
        onRemind={jest.fn()}
      />,
    );
    expect(screen.queryByRole("button", { name: "cancelInvoice" })).not.toBeInTheDocument();
  });
});
