import { render, screen, waitFor } from "@testing-library/react";

import VerifyLicensePage from "./page";

jest.mock("next/navigation", () => ({
  useParams: () => ({ id: "42" }),
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

const apiRequest = jest.fn();
jest.mock("@/lib/api", () => ({
  apiRequest: (...args: unknown[]) => apiRequest(...args),
}));

describe("Public license verify page", () => {
  beforeEach(() => {
    apiRequest.mockReset();
  });

  it("shows a suspended license as not valid without case details", async () => {
    apiRequest.mockResolvedValue({
      valid: false,
      status: "not_valid",
      year: 2026,
      license_type_name: "Annual",
    });
    render(<VerifyLicensePage />);
    await waitFor(() => {
      expect(screen.getByText("status_not_valid")).toBeInTheDocument();
    });
    expect(screen.getByText("Annual 2026")).toBeInTheDocument();
    expect(screen.queryByText(/investigation/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/competing/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/suspended/i)).not.toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/api/public/verify-license/42/");
  });

  it("shows not valid for an unknown license", async () => {
    apiRequest.mockResolvedValue({
      valid: false,
      status: "not_valid",
      year: null,
      license_type_name: "",
    });
    render(<VerifyLicensePage />);
    await waitFor(() => {
      expect(screen.getByText("status_not_valid")).toBeInTheDocument();
    });
  });
});
