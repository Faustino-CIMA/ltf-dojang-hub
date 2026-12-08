import { fireEvent, render, screen } from "@testing-library/react";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

import { MASKED_SECRET_NUMBER } from "@/lib/mask-secret";

import { SubsidyYouthNumber } from "./subsidy-youth-number";

jest.mock("@/lib/member-verification", () => ({
  revealSocialSecurityNumber: jest.fn(() => Promise.resolve({ social_security_number: "1893120105732" })),
}));

describe("SubsidyYouthNumber", () => {
  it("shows the mask, reveals that member only, and does not save the bullets", async () => {
    const { revealSocialSecurityNumber } = await import("@/lib/member-verification");
    const onCommit = jest.fn();
    render(<SubsidyYouthNumber memberId={4} value={MASKED_SECRET_NUMBER} onCommit={onCommit} />);
    const input = screen.getByLabelText("subsidiesNationalId") as HTMLInputElement;
    expect(input.value).toBe(MASKED_SECRET_NUMBER);
    expect(input.value).not.toMatch(/\d/);
    fireEvent.blur(input);
    expect(onCommit).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "showNumber" }));
    expect(revealSocialSecurityNumber).toHaveBeenCalledWith(4);
    expect(await screen.findByDisplayValue("1893120105732")).toBeInTheDocument();
    fireEvent.blur(input);
    expect(onCommit).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { value: "1971100213046" } });
    fireEvent.blur(input);
    expect(onCommit).toHaveBeenCalledWith("1971100213046");
  });
});
