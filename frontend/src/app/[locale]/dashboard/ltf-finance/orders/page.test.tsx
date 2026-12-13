import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import LtfFinanceOrdersPage from "@/app/[locale]/dashboard/ltf-finance/orders/page";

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
  useTranslations: () => (key: string) => key,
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

describe("Finance orders scheduled filter", () => {
  beforeEach(() => {
    replace.mockClear();
    issue = "scheduled_licenses";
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
