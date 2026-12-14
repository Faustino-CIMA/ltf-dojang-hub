import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import LtfFinanceLicenseSettingsPage from "@/app/[locale]/dashboard/ltf-finance/settings/settings-screen";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace: jest.fn(), push: jest.fn() }),
  usePathname: () => "/en/dashboard/ltf-finance/settings",
  useSearchParams: () => ({
    get: (key: string) => (key === "tab" ? "club-fees" : null),
    toString: () => "tab=club-fees",
  }),
}));

jest.mock("@/lib/api", () => ({
  apiRequest: jest.fn(async () => ({ role: "ltf_finance", desks: [{ desk: "ltf_finance" }] })),
  API_URL: "http://localhost:8000",
}));

jest.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string) => key,
}));

jest.mock("@/components/club-selection-provider", () => {
  const actual = jest.requireActual("@/components/club-selection-provider");
  return {
    ...actual,
    useClubSelection: () => ({ selectedClubId: null, clubs: [], setSelectedClubId: jest.fn() }),
  };
});

jest.mock("@/lib/club-admin-api", () => ({
  getClubs: jest.fn(async () => []),
  updateClub: jest.fn(),
}));

jest.mock("@/lib/ltf-finance-api", () => ({
  getFinanceLicenseTypes: jest.fn(async () => []),
  getLicensePrices: jest.fn(async () => []),
  getClubFeeTypes: jest.fn(async () => [
    {
      id: 4,
      name: "Annual club fee",
      code: "annual-club",
      description: "Once a year",
      cadence: "annual",
      year: null,
      module_id: null,
      is_active: false,
      current_amount: "25.00",
      current_currency: "EUR",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
  ]),
  getClubFeePrices: jest.fn(async () => [
    {
      id: 2,
      fee_type: 4,
      amount: "25.00",
      currency: "EUR",
      effective_from: "2026-06-01",
      created_by: null,
      created_at: "2026-06-02T10:00:00Z",
    },
    {
      id: 1,
      fee_type: 4,
      amount: "10.00",
      currency: "EUR",
      effective_from: "2026-01-01",
      created_by: null,
      created_at: "2026-01-02T10:00:00Z",
    },
  ]),
  getClubFeeBillingSchedules: jest.fn(async () => []),
  getClubFeeBillingStatus: jest.fn(async () => ({ charges: [] })),
  getModuleBundles: jest.fn(async () => []),
  getModuleSubscriptionSettings: jest.fn(async () => null),
  createClubFeeBilling: jest.fn(),
  createClubFeePrice: jest.fn(),
  createClubFeeType: jest.fn(),
  createLicensePrice: jest.fn(),
  deleteClubFeeType: jest.fn(),
  deleteFinanceLicenseType: jest.fn(),
  updateClubFeeType: jest.fn(),
  createModuleBundle: jest.fn(),
  updateModuleBundle: jest.fn(),
  deleteModuleBundle: jest.fn(),
  updateModuleSubscriptionSettings: jest.fn(),
  updateClubFeeBillingSchedule: jest.fn(),
}));

beforeAll(() => {
  HTMLElement.prototype.hasPointerCapture = () => false;
  HTMLElement.prototype.setPointerCapture = () => undefined;
  HTMLElement.prototype.releasePointerCapture = () => undefined;
  HTMLElement.prototype.scrollIntoView = () => undefined;
});

describe("Club fees settings tab", () => {
  it("uses the shared row menu, inactive badge, outline save, and a sortable price history", async () => {
    render(<LtfFinanceLicenseSettingsPage />);
    expect(await screen.findByRole("heading", { name: "Annual club fee" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "clubFeesTitle" })).not.toBeInTheDocument();
    expect(screen.getByText("clubFeeInactiveLabel")).toBeInTheDocument();
    expect(screen.queryByText(/· clubFeeInactiveLabel/)).not.toBeInTheDocument();

    const add = screen.getByRole("button", { name: "clubFeeCreateAction" });
    expect(add).toHaveAttribute("data-variant", "primary");
    const save = screen.getByRole("button", { name: "priceSaveButton" });
    expect(save).toHaveAttribute("data-variant", "outline");
    expect(screen.getByLabelText("clubFeeAmountLabel")).toBeInTheDocument();
    expect(screen.getByLabelText("priceEffectiveFromLabel")).toHaveAttribute("type", "date");

    fireEvent.click(screen.getByRole("button", { name: "rowActionsLabel" }));
    const menu = await screen.findByRole("menu", { name: "rowActionsLabel" });
    const items = within(menu).getAllByRole("menuitem");
    expect(items[0]).toHaveAccessibleName("clubFeeEditAction");
    expect(items[items.length - 1]).toHaveAccessibleName("deleteAction");

    const history = screen.getByRole("table");
    expect(within(history).getAllByRole("row")[1]).toHaveTextContent("25.00 EUR");
    fireEvent.click(within(history).getByRole("button", { name: "clubFeeAmountLabel" }));
    await waitFor(() => {
      expect(within(history).getAllByRole("row")[1]).toHaveTextContent("10.00 EUR");
    });
  });
});
