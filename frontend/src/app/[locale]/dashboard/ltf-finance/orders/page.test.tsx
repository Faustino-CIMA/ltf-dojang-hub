import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import LtfFinanceOrdersPage from "@/app/[locale]/dashboard/ltf-finance/orders/page";
import { getFinanceOrdersPage } from "@/lib/ltf-finance-api";

const replace = jest.fn();
let issue: string | null = "scheduled_licenses";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: jest.fn() }),
  usePathname: () => "/en/dashboard/ltf-finance/orders",
  useSearchParams: () => ({
    get: (key: string) => (key === "issue" ? issue : null),
  }),
}));

jest.mock("@/lib/api", () => ({
  apiRequest: jest.fn(async () => ({ role: "ltf_finance", desks: [{ desk: "ltf_finance" }] })),
  API_URL: "http://localhost:8000",
}));

jest.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string, values?: Record<string, string | number>) => {
    if (key === "stuckLicenseReasonBlockedByActive") {
      return `Blocked by active ${values?.type} ${values?.year} license`;
    }
    return key;
  },
}));

jest.mock("@/components/club-selection-provider", () => {
  const actual = jest.requireActual("@/components/club-selection-provider");
  return {
    ...actual,
    useClubSelection: () => ({ selectedClubId: null, clubs: [], setSelectedClubId: jest.fn() }),
  };
});

jest.mock("@/lib/ltf-finance-api", () => ({
  getFinanceOrdersPage: jest.fn(async () => ({ results: [], count: 0 })),
}));

const mockedOrders = getFinanceOrdersPage as jest.MockedFunction<typeof getFinanceOrdersPage>;

describe("Finance orders scheduled filter", () => {
  beforeEach(() => {
    replace.mockClear();
    issue = "scheduled_licenses";
    mockedOrders.mockResolvedValue({ results: [], count: 0, next: null, previous: null });
  });

  it("shows the scheduled banner and clears it on reset", async () => {
    render(<LtfFinanceOrdersPage />);
    expect(await screen.findByText("scheduledOrdersFilterMessage")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "resetFilters" }));
    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/en/dashboard/ltf-finance/orders");
    });
  });
});

describe("Finance orders stuck pending filter", () => {
  beforeEach(() => {
    replace.mockClear();
    issue = "paid_pending_licenses";
    mockedOrders.mockImplementation(async (params) => {
      if (params.issue === "paid_pending_licenses") {
        return {
          results: [
            {
              id: 31,
              order_number: "ORD-LTF-2026-003",
              club: 1,
              club_name: "Example Dojang",
              member: 2,
              status: "paid",
              currency: "EUR",
              subtotal: "30.00",
              tax_total: "0.00",
              total: "30.00",
              created_at: "2026-12-28T10:00:00Z",
              updated_at: "2026-12-28T10:00:00Z",
              stuck_license_reasons: [
                {
                  license_id: 44,
                  member_name: "Keller Lea",
                  license_type_name: "Annual",
                  year: 2026,
                  code: "blocked_by_active",
                  conflicting_license_name: "Semi",
                  conflicting_license_year: 2026,
                },
              ],
            },
          ],
          count: 1,
          next: null,
          previous: null,
        };
      }
      return { results: [], count: 0, next: null, previous: null };
    });
  });

  it("shows why a paid license could not be activated", async () => {
    render(<LtfFinanceOrdersPage />);
    expect(await screen.findByText("paidOrdersPendingLicensesFilterMessage")).toBeInTheDocument();
    expect(await screen.findByText("Keller Lea: Blocked by active Semi 2026 license")).toBeInTheDocument();
  });
});
