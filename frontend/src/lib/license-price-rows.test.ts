import { classifyLicensePrices, licensePriceAmountIsValid } from "./license-price-rows";

const today = "2026-12-13";

function price(id: number, effectiveFrom: string, amount: string, createdAt = `${effectiveFrom}T00:00:00Z`) {
  return {
    id,
    amount,
    currency: "EUR",
    effective_from: effectiveFrom,
    created_at: createdAt,
  };
}

describe("License price rows", () => {
  it("keeps a future price scheduled and the earlier price active", () => {
    const summary = classifyLicensePrices(
      [price(2, "2027-01-01", "45.00"), price(1, "2026-01-01", "30.00")],
      today,
    );
    expect(summary.status).toBe("active");
    expect(summary.active?.amount).toBe("30.00");
    expect(summary.scheduled?.amount).toBe("45.00");
    expect(summary.rows.map((row) => [row.amount, row.state])).toEqual([
      ["45.00", "scheduled"],
      ["30.00", "active"],
    ]);
  });

  it("marks an earlier price as past once a later price has started", () => {
    const summary = classifyLicensePrices(
      [price(1, "2025-01-01", "20.00"), price(2, "2026-06-01", "30.00")],
      today,
    );
    expect(summary.active?.id).toBe(2);
    expect(summary.scheduled).toBeNull();
    expect(summary.rows.find((row) => row.id === 1)?.state).toBe("past");
  });

  it("uses the latest created row when two prices start on the same day", () => {
    const summary = classifyLicensePrices(
      [
        price(1, "2026-01-01", "20.00", "2026-01-01T08:00:00Z"),
        price(2, "2026-01-01", "30.00", "2026-01-01T18:00:00Z"),
      ],
      today,
    );
    expect(summary.active?.id).toBe(2);
    expect(summary.rows.find((row) => row.id === 1)?.state).toBe("past");
  });

  it("shows scheduled when every price is still in the future", () => {
    const summary = classifyLicensePrices([price(1, "2027-01-01", "45.00")], today);
    expect(summary.status).toBe("scheduled");
    expect(summary.active).toBeNull();
    expect(summary.scheduled?.amount).toBe("45.00");
  });

  it("shows no active price when there are no rows", () => {
    const summary = classifyLicensePrices([], today);
    expect(summary.status).toBe("no_active_price");
    expect(summary.active).toBeNull();
    expect(summary.scheduled).toBeNull();
  });

  it("picks the soonest future price as the scheduled one", () => {
    const summary = classifyLicensePrices(
      [price(1, "2027-06-01", "50.00"), price(2, "2027-01-01", "40.00")],
      today,
    );
    expect(summary.scheduled?.id).toBe(2);
  });

  it("accepts a decimal amount and refuses an empty one", () => {
    expect(licensePriceAmountIsValid("")).toBe(false);
    expect(licensePriceAmountIsValid("30.00")).toBe(true);
    expect(licensePriceAmountIsValid("12,5")).toBe(true);
    expect(licensePriceAmountIsValid("-1")).toBe(false);
    expect(licensePriceAmountIsValid("1.234")).toBe(false);
  });
});
