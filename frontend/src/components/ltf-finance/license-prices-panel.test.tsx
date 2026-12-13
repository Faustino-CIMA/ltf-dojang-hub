import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { LicensePricesPanel } from "@/components/ltf-finance/license-prices-panel";
import type { FinanceLicenseType, LicensePrice } from "@/lib/ltf-finance-api";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

const today = "2026-12-13";

function licenseType(overrides: Partial<FinanceLicenseType> = {}): FinanceLicenseType {
  return {
    id: 3,
    name: "Annual",
    code: "annual",
    description: "",
    is_archived: false,
    policy: null,
    ...overrides,
  } as FinanceLicenseType;
}

function price(overrides: Partial<LicensePrice>): LicensePrice {
  return {
    id: 1,
    license_type: 3,
    license_type_name: "Annual",
    amount: "30.00",
    currency: "EUR",
    effective_from: "2026-01-01",
    created_by: null,
    created_at: "2026-01-01T00:00:00Z",
    ...overrides,
  };
}

function renderPrices(rows: LicensePrice[], onSave = jest.fn()) {
  render(
    <LicensePricesPanel
      licenseTypes={[licenseType()]}
      prices={rows}
      today={today}
      onlyWithoutActivePrice={false}
      onSave={onSave}
    />,
  );
  return onSave;
}

describe("License prices panel", () => {
  it("does not show a future price as the current price", () => {
    renderPrices([
      price({ id: 1, amount: "30.00", effective_from: "2026-01-01" }),
      price({ id: 2, amount: "45.00", effective_from: "2027-01-01", created_at: "2026-06-01T00:00:00Z" }),
    ]);
    const row = screen.getByRole("button", { name: /Annual/ });
    expect(row).toHaveTextContent("30.00 EUR");
    expect(row).toHaveTextContent("01.01.2026");
    expect(row).toHaveTextContent("45.00 EUR");
    expect(row).toHaveTextContent("01.01.2027");
    expect(row).toHaveTextContent("licensePriceStatusActive");
    expect(row).not.toHaveTextContent("licensePriceStatusScheduled");
  });

  it("shows scheduled when the only price starts later", () => {
    renderPrices([price({ amount: "45.00", effective_from: "2027-01-01" })]);
    const row = screen.getByRole("button", { name: /Annual/ });
    expect(row).toHaveTextContent("licensePriceStatusScheduled");
    expect(row).toHaveTextContent("45.00 EUR");
    expect(row.textContent?.indexOf("—")).toBeLessThan(row.textContent?.indexOf("45.00 EUR") ?? 0);
  });

  it("shows no active price when the type has no rows", () => {
    renderPrices([]);
    expect(screen.getByRole("button", { name: /Annual/ })).toHaveTextContent("licensePriceStatusNone");
  });

  it("adds a price from the side panel only after a valid amount", async () => {
    const onSave = renderPrices([price({})]);
    fireEvent.click(screen.getByRole("button", { name: /Annual/ }));
    const panel = screen.getByRole("dialog", { name: "Annual" });
    expect(panel).toHaveTextContent("30.00 EUR");
    expect(panel).toHaveTextContent("licensePriceStatusActive");
    const save = screen.getByRole("button", { name: "priceSaveButton" });
    expect(save).toBeDisabled();
    fireEvent.change(screen.getByLabelText("priceAmountLabel"), { target: { value: "12.50" } });
    expect(save).toBeEnabled();
    fireEvent.click(save);
    await waitFor(() =>
      expect(onSave).toHaveBeenCalledWith(3, {
        amount: "12.50",
        effectiveFrom: "",
        currency: "EUR",
      }),
    );
    await waitFor(() => expect(screen.getByRole("button", { name: "priceSaveButton" })).toBeDisabled());
  });
});
