import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { ManualVerifyControl } from "./manual-verify-control";

const getMemberVerification = jest.fn();
const markVerifiedWithoutCard = jest.fn();

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
}));

jest.mock("@/lib/member-verification", () => ({
  getMemberVerification: (...args: unknown[]) => getMemberVerification(...args),
  markVerifiedWithoutCard: (...args: unknown[]) => markVerifiedWithoutCard(...args),
}));

const openState = {
  status: "unverified",
  verified: false,
  method: "",
  verified_at: null,
  locked_fields: [],
  country: "LU",
  has_number: true,
  manual_reason: "",
};

describe("ManualVerifyControl", () => {
  beforeEach(() => {
    getMemberVerification.mockReset();
    markVerifiedWithoutCard.mockReset();
    getMemberVerification.mockResolvedValue(openState);
  });

  it("hides the button when the role cannot mark the member", async () => {
    render(<ManualVerifyControl memberId={4} canMark={false} />);
    await waitFor(() => expect(getMemberVerification).not.toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: "markVerified" })).not.toBeInTheDocument();
  });

  it("confirms the default reason and then shows the manual hint", async () => {
    const onVerified = jest.fn();
    markVerifiedWithoutCard.mockResolvedValue({
      ...openState,
      status: "verified",
      verified: true,
      method: "manual",
      verified_at: "2026-12-07T10:00:00Z",
      manual_reason: "eu_staff",
    });
    render(<ManualVerifyControl memberId={4} canMark onVerified={onVerified} />);
    fireEvent.click(await screen.findByRole("button", { name: "markVerified" }));
    expect(await screen.findByRole("heading", { name: "markVerifiedTitle" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "markVerifiedEu" })).toBeChecked();
    expect(markVerifiedWithoutCard).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "markVerifiedConfirm" }));
    await waitFor(() => expect(markVerifiedWithoutCard).toHaveBeenCalledWith(4, "eu_staff", ""));
    expect(onVerified).toHaveBeenCalled();
    expect(await screen.findByText("verifiedManually")).toBeInTheDocument();
    expect(screen.getByText("markVerifiedEu")).toBeInTheDocument();
    expect(screen.getByText("verifiedOn 07.12.2026")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "markVerified" })).not.toBeInTheDocument();
  });

  it("requires a note for Other and shows a translated error", async () => {
    markVerifiedWithoutCard.mockRejectedValue(new Error("birth_mismatch"));
    render(<ManualVerifyControl memberId={4} canMark />);
    fireEvent.click(await screen.findByRole("button", { name: "markVerified" }));
    fireEvent.click(screen.getByRole("radio", { name: "markVerifiedOther" }));
    fireEvent.click(screen.getByRole("button", { name: "markVerifiedConfirm" }));
    expect(await screen.findByText("markVerifiedReasonRequired")).toBeInTheDocument();
    expect(markVerifiedWithoutCard).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("markVerifiedNote"), { target: { value: "Institution scheme" } });
    fireEvent.click(screen.getByRole("button", { name: "markVerifiedConfirm" }));
    await waitFor(() => expect(markVerifiedWithoutCard).toHaveBeenCalledWith(4, "other", "Institution scheme"));
    expect(await screen.findByText("markVerifiedBirth")).toBeInTheDocument();
  });
});
