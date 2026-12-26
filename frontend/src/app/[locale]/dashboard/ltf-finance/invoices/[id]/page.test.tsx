import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";

import LtfFinanceInvoiceDetailPage from "@/app/[locale]/dashboard/ltf-finance/invoices/[id]/page";
import { getFinanceInvoice, getFinanceMembers, getFinanceOrder } from "@/lib/ltf-finance-api";

jest.mock("next-intl", () => {
  const translate = (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key;
  return {
    useTranslations: () => translate,
    useLocale: () => "en",
  };
});

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "4" }),
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  usePathname: () => "/en/dashboard/ltf-finance/invoices/4",
}));

jest.mock("@/components/ltf-finance/ltf-finance-layout", () => ({
  LtfFinanceLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

jest.mock("@/lib/invoice-pdf", () => ({
  downloadInvoicePdf: jest.fn(),
  openCreditNotePdf: jest.fn(),
}));

jest.mock("@/lib/ltf-finance-api", () => {
  const actual = jest.requireActual("@/lib/ltf-finance-api");
  return {
    ...actual,
    getFinanceInvoice: jest.fn(),
    getFinanceOrder: jest.fn(),
    getFinanceMembers: jest.fn(),
    createFinanceCreditNote: jest.fn(),
    cancelFinanceInvoice: jest.fn(),
    recordFinanceRefund: jest.fn(),
    sendFinanceInvoiceReminder: jest.fn(),
  };
});

describe("LTF Finance invoice detail layout", () => {
  it("places credit notes, payments and refunds above the line items", async () => {
    jest.mocked(getFinanceInvoice).mockResolvedValue({
      id: 4,
      invoice_number: "INV-2026-0004",
      order: 8,
      club: 1,
      member: 2,
      status: "paid",
      currency: "EUR",
      subtotal: "120.00",
      tax_total: "0.00",
      total: "120.00",
      credited_total: "50.00",
      outstanding: "0.00",
      refund_due: "50.00",
      credit_notes: [
        {
          id: 9,
          credit_number: "CN-2026-0001",
          amount: "50.00",
          reason: "Licence cancelled",
          created_at: "2026-12-08T11:00:00Z",
          has_pdf: true,
        },
      ],
      issued_at: "2026-12-08T11:00:00Z",
      paid_at: "2026-12-08T12:00:00Z",
      created_at: "2026-12-08T11:00:00Z",
      updated_at: "2026-12-08T11:00:00Z",
    });
    jest.mocked(getFinanceOrder).mockResolvedValue({
      id: 8,
      order_number: "ORD-2026-0008",
      club: 1,
      member: null,
      status: "paid",
      currency: "EUR",
      subtotal: "120.00",
      tax_total: "0.00",
      total: "120.00",
      created_at: "2026-12-08T11:00:00Z",
      updated_at: "2026-12-08T11:00:00Z",
      items: [
        {
          id: 1,
          license: null,
          price_snapshot: "30.00",
          quantity: 1,
          member_first_name: "Lea",
          member_last_name: "Keller",
          credited: true,
          credit_number: "CN-2026-0001",
        },
      ],
    });
    jest.mocked(getFinanceMembers).mockResolvedValue([]);

    render(<LtfFinanceInvoiceDetailPage />);
    expect(await screen.findByText("INV-2026-0004")).toBeInTheDocument();
    const creditHeading = await screen.findByRole("heading", { name: "creditNotesTitle" });
    const itemsHeading = screen.getByRole("heading", { name: /invoiceItemsTitle/ });
    expect(creditHeading.compareDocumentPosition(itemsHeading) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole("button", { name: "downloadCreditNote" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "refundRecord" })).toBeInTheDocument();
  });
});
