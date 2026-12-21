import { render, screen } from "@testing-library/react";

import { getModuleMonitor } from "@/lib/ltf-finance-api";

import { ModuleMonitorScreen } from "./module-monitor-screen";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string) => key,
}));

jest.mock("@/lib/club-admin-api", () => ({
  getClubs: jest.fn(async () => []),
}));

jest.mock("@/lib/ltf-finance-api", () => ({
  getModuleMonitor: jest.fn(),
  cancelOrRefundModuleInvoice: jest.fn(),
  grantModule: jest.fn(),
  markModuleInvoicePaid: jest.fn(),
}));

jest.mock("@/lib/invoice-pdf", () => ({
  downloadInvoicePdf: jest.fn(),
}));

const load = getModuleMonitor as jest.Mock;

describe("Module monitor", () => {
  it("shows a switched-off module with its reason", async () => {
    load.mockResolvedValue({
      counts: { active: 0, renewing: 0, grace: 0, readonly: 0, switched_off: 1, unpaid: 0 },
      rows: [
        {
          purchase_id: 3,
          club_id: 2,
          club_name: "Example Club",
          name: "Competition",
          module_ids: ["competition"],
          status: "switched_off",
          switched_off: true,
          switched_off_reason: "Closed for the season",
          ends_at: "2027-11-02",
          days_left: 10,
          next_amount: null,
          unit_amount: null,
          minimum_amount: null,
          currency: "EUR",
          invoice_id: null,
          invoice_number: null,
          invoice_age_days: null,
          invoice_status: null,
          refund_invoice_id: null,
          refund_invoice_number: null,
        },
      ],
    });
    render(<ModuleMonitorScreen />);
    expect(await screen.findByText("modulesStatusSwitchedOff")).toBeInTheDocument();
    expect(screen.getByText("Closed for the season")).toBeInTheDocument();
  });
});
