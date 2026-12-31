import { render, screen, waitFor } from "@testing-library/react";

import VerifyLicensePage from "./page";

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "42" }),
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string>) => {
    if (key === "dates") {
      return `${values?.start} – ${values?.end}`;
    }
    return key;
  },
}));

const apiRequest = jest.fn();
jest.mock("@/lib/api", () => ({
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

describe("Public license verify page", () => {
  beforeEach(() => {
    apiRequest.mockReset();
  });

  it("shows a suspended license without case details", async () => {
    apiRequest.mockResolvedValue({
      valid: false,
      status: "suspended",
      year: 2026,
      license_type_name: "Annual",
      start_date: "2026-01-01",
      end_date: "2026-12-31",
    });
    render(<VerifyLicensePage />);
    await waitFor(() => {
      expect(screen.getByText("status_suspended")).toBeInTheDocument();
    });
    expect(screen.getByText("Annual 2026")).toBeInTheDocument();
    expect(screen.getByText("01.01.2026 – 31.12.2026")).toBeInTheDocument();
    expect(screen.queryByText(/investigation/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/competing/i)).not.toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/api/public/verify-license/42/");
  });

  it("shows not valid for an unknown license", async () => {
    apiRequest.mockResolvedValue({
      valid: false,
      status: "not_valid",
      year: null,
      license_type_name: "",
      start_date: null,
      end_date: null,
    });
    render(<VerifyLicensePage />);
    await waitFor(() => {
      expect(screen.getByText("status_not_valid")).toBeInTheDocument();
    });
  });
});
