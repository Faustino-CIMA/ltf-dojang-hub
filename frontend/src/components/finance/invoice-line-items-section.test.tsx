import { fireEvent, render, screen } from "@testing-library/react";

import { InvoiceLineItemsSection } from "@/components/finance/invoice-line-items-section";
import { FinanceOrder } from "@/lib/ltf-finance-api";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
}));

function orderWithItems(count: number): FinanceOrder {
  return {
    id: 8,
    order_number: "ORD-2026-0008",
    club: 1,
    member: null,
    status: "paid",
    currency: "EUR",
    subtotal: "30.00",
    tax_total: "0.00",
    total: "30.00",
    created_at: "2026-12-08T11:00:00Z",
    updated_at: "2026-12-08T11:00:00Z",
    items: Array.from({ length: count }, (_, index) => ({
      id: index + 1,
      license: {
        id: index + 1,
        member: index + 1,
        club: 1,
        license_type: 1,
        year: 2026,
        status: index === 0 ? "revoked" : "active",
        issued_at: null,
        created_at: "2026-12-08T11:00:00Z",
        updated_at: "2026-12-08T11:00:00Z",
      },
      price_snapshot: "30.00",
      quantity: 1,
      member_id: index + 1,
      member_first_name: "Lea",
      member_last_name: index === 0 ? "Keller" : `Member${index}`,
      member_ltf_licenseid: `LTF-${index + 1}`,
      credited: index === 0,
      credit_number: index === 0 ? "CN-2026-0001" : "",
    })),
  };
}

const labels = {
  title: "Invoice items",
  itemLabel: "Item",
  memberLabel: "Member",
  licenseLabel: "LTF LICENSE",
  yearLabel: "Year",
  quantityLabel: "Qty",
  unitPriceLabel: "Unit",
  lineTotalLabel: "Subtotal",
  creditedLabel: "Credited",
  pageLabel: ({ current, total }: { current: number; total: number }) => `Page ${current} of ${total}`,
  previousLabel: "Previous",
  nextLabel: "Next",
};

describe("InvoiceLineItemsSection", () => {
  it("keeps a credited line visible and paginates a long invoice", () => {
    render(
      <InvoiceLineItemsSection
        order={orderWithItems(60)}
        members={[]}
        unknownMemberLabel="Unknown"
        labels={labels}
      />,
    );
    expect(screen.getByText("invoiceItemsCount 60")).toBeInTheDocument();
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.getByText("CN-2026-0001")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.queryByText("KELLER Lea")).not.toBeInTheDocument();
  });

  it("finds a credited line by search", () => {
    render(
      <InvoiceLineItemsSection
        order={orderWithItems(3)}
        members={[]}
        unknownMemberLabel="Unknown"
        labels={labels}
      />,
    );
    fireEvent.change(screen.getByLabelText("invoiceItemsSearchPlaceholder"), {
      target: { value: "Keller" },
    });
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.queryByText("MEMBER1 Lea")).not.toBeInTheDocument();
  });
});
