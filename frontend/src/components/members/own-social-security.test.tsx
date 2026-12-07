import { act, fireEvent, render, screen } from "@testing-library/react";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

import { MASKED_SECRET_NUMBER } from "@/lib/mask-secret";

import { OwnSocialSecurity } from "./own-social-security";

jest.mock("@/lib/member-verification", () => ({
  revealSocialSecurityNumber: jest.fn(() => Promise.resolve({ social_security_number: "1893120105732" })),
}));

describe("OwnSocialSecurity", () => {
  it("shows only this member's masked number, then hides it again", async () => {
    jest.useFakeTimers({ advanceTimers: true });
    const { revealSocialSecurityNumber } = await import("@/lib/member-verification");
    const { rerender } = render(<OwnSocialSecurity memberId={4} value="" />);
    expect(screen.queryByLabelText("ssn")).not.toBeInTheDocument();
    rerender(<OwnSocialSecurity memberId={4} value={MASKED_SECRET_NUMBER} />);
    const input = screen.getByLabelText("ssn") as HTMLInputElement;
    expect(input.value).toBe(MASKED_SECRET_NUMBER);
    expect(input.value).not.toMatch(/\d/);
    expect(input).toHaveAttribute("readonly");
    fireEvent.click(screen.getByRole("button", { name: "showNumber" }));
    expect(revealSocialSecurityNumber).toHaveBeenCalledTimes(1);
    expect(revealSocialSecurityNumber).toHaveBeenCalledWith(4);
    expect(await screen.findByDisplayValue("1893120105732")).toBeInTheDocument();
    expect(input).toHaveAttribute("readonly");
    act(() => {
      jest.advanceTimersByTime(30_000);
    });
    expect(input.value).toBe(MASKED_SECRET_NUMBER);
    expect(input.value).not.toMatch(/\d/);
    jest.useRealTimers();
  });
});