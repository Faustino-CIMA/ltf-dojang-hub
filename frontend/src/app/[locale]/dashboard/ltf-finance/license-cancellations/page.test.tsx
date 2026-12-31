import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";

import LicenseCancellationsPage from "@/app/[locale]/dashboard/ltf-finance/license-cancellations/page";
import {
  getLicenseCancellationCounts,
  getLicenseCancellations,
} from "@/lib/license-cancellation-api";

const push = jest.fn();
const replace = jest.fn();
let search = "";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace }),
  useSearchParams: () => new URLSearchParams(search),
}));

jest.mock("@/components/ltf-finance/ltf-finance-layout", () => ({
  LtfFinanceLayout: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

jest.mock("@/components/finance/finance-list-filters", () => ({
  FinanceListFilters: ({ status }: { status: ReactNode }) => <>{status}</>,
}));

jest.mock("@/lib/license-cancellation-api", () => ({
  getLicenseCancellations: jest.fn(),
  getLicenseCancellationCounts: jest.fn(),
}));

const pending = {
  id: 1,
  status: "pending",
  reason: "Duplicate",
  decline_reason: "",
  requester_desk: "club_admin",
  requester_name: "KELLER Lea",
  club_id: 3,
  club_name: "Example Dojang",
  invoice_id: 9,
  invoice_number: "INV-2026-0009",
  invoice_status: "paid",
  currency: "EUR",
  credit_note_id: null,
  credit_number: "",
  created_at: "2026-12-08T11:00:00Z",
  resolved_at: null,
  resolved_by_name: "",
  total: "30.00",
  lines: [],
};

const approved = {
  ...pending,
  id: 2,
  status: "approved",
  invoice_number: "INV-2026-0010",
  credit_note_id: 4,
  credit_number: "CN-2026-0004",
  resolved_at: "2026-12-09T11:00:00Z",
  resolved_by_name: "FINANCE Lea",
};

describe("License cancellation history tabs", () => {
  beforeEach(() => {
    search = "";
    push.mockReset();
    replace.mockReset();
    jest.mocked(getLicenseCancellationCounts).mockResolvedValue({
      pending: 1,
      approved: 1,
      declined: 0,
      all: 2,
    });
    jest.mocked(getLicenseCancellations).mockImplementation(async (status = "pending") => {
      if (status === "approved") {
        return [approved];
      }
      if (status === "all") {
        return [pending, approved];
      }
      return [pending];
    });
  });

  it("opens on the Open tab and keeps a closed request on Approved", async () => {
    render(<LicenseCancellationsPage />);
    expect(await screen.findByText("INV-2026-0009")).toBeInTheDocument();
    expect(getLicenseCancellations).toHaveBeenCalledWith("pending");
    expect(screen.getByRole("radio", { name: /cancellationTabOpen/ })).toHaveAttribute("aria-checked", "true");

    fireEvent.click(screen.getByRole("radio", { name: /cancellationTabApproved/ }));
    expect(replace).toHaveBeenCalledWith("/en/dashboard/ltf-finance/license-cancellations?status=approved");
  });

  it("shows resolver, date, and credit note on an approved history row", async () => {
    search = "status=approved";
    render(<LicenseCancellationsPage />);
    expect(await screen.findByText("INV-2026-0010")).toBeInTheDocument();
    expect(screen.getByText("FINANCE Lea")).toBeInTheDocument();
    expect(screen.getByText("CN-2026-0004")).toBeInTheDocument();
    expect(screen.getByText("09.12.2026")).toBeInTheDocument();
    fireEvent.click(screen.getByText("INV-2026-0010"));
    await waitFor(() => {
      expect(push).toHaveBeenCalledWith(
        "/en/dashboard/ltf-finance/license-cancellations/2?status=approved",
      );
    });
  });
});
