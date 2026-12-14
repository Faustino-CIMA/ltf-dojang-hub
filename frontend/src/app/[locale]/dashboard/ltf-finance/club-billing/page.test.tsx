import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import ClubBillingPage from "@/app/[locale]/dashboard/ltf-finance/club-billing/page";
import { getRoleNavDefs } from "@/lib/role-nav";

const mockBillingStatus = jest.fn(async (year: number) => ({ year, charges: [] as never[] }));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace: jest.fn(), push: jest.fn() }),
  usePathname: () => "/en/dashboard/ltf-finance/club-billing",
  useSearchParams: () => ({ get: () => null, toString: () => "" }),
}));

jest.mock("@/lib/api", () => ({
  apiRequest: jest.fn(async () => ({ role: "ltf_finance", desks: [{ desk: "ltf_finance" }] })),
  API_URL: "http://localhost:8000",
}));

jest.mock("next-intl", () => {
  const translate = (key: string) => key;
  return {
    useLocale: () => "en",
    useTranslations: () => translate,
  };
});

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
  getClubFeeTypes: jest.fn(async () => []),
  getClubFeeBillingSchedules: jest.fn(async () => []),
  getClubFeeBillingStatus: (year: number) => mockBillingStatus(year),
  createClubFeeBilling: jest.fn(),
  updateClubFeeBillingSchedule: jest.fn(),
}));

describe("Bill clubs page", () => {
  beforeEach(() => {
    mockBillingStatus.mockClear();
  });

  it("sits between Orders and Invoices for the finance role", () => {
    const ids = getRoleNavDefs("ltf_finance").map((item) => item.id);
    expect(ids[ids.indexOf("orders") + 1]).toBe("club-billing");
    expect(ids[ids.indexOf("club-billing") + 1]).toBe("invoices");
    const entry = getRoleNavDefs("ltf_finance").find((item) => item.id === "club-billing");
    expect(entry?.href("de")).toBe("/de/dashboard/ltf-finance/club-billing");
  });

  it("shows Bill clubs and loads charges only for a four-digit year", async () => {
    render(<ClubBillingPage />);
    expect(await screen.findByRole("heading", { name: "navBillClubs" })).toBeInTheDocument();
    expect(screen.getByText("billClubsSubtitle")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "navBillClubs" })).toHaveAttribute(
      "href",
      "/en/dashboard/ltf-finance/club-billing",
    );
    await waitFor(() => expect(mockBillingStatus).toHaveBeenCalledWith(new Date().getFullYear()));
    const callsAfterReadyYear = mockBillingStatus.mock.calls.length;
    fireEvent.change(screen.getByLabelText("clubFeeBillingYearLabel"), { target: { value: "20" } });
    expect(mockBillingStatus).toHaveBeenCalledTimes(callsAfterReadyYear);
    fireEvent.change(screen.getByLabelText("clubFeeBillingYearLabel"), { target: { value: "2025" } });
    await waitFor(() => expect(mockBillingStatus).toHaveBeenCalledWith(2025));
  });
});
