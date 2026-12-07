import { fireEvent, render, screen } from "@testing-library/react";

import { MediaConsentBadge } from "./media-consent-badge";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) =>
    ({
      mediaSocial: "Social media",
      webpage: "Web page",
      printMedia: "Print media",
      mediaAllAllowed: "All allowed",
      mediaNoneAllowed: "None allowed",
      mediaBadge: "Publication",
    })[key] || key,
}));

describe("MediaConsentBadge", () => {
  it("uses green, yellow, and an outline, and never names a network", () => {
    const { rerender } = render(<MediaConsentBadge social web print />);
    const all = screen.getByRole("button", { name: "Publication: All allowed" });
    expect(all).toHaveClass("badge-success");
    expect(all).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(all);
    expect(all).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByText("All allowed").length).toBeGreaterThan(1);

    rerender(<MediaConsentBadge social={false} web print={false} />);
    const mixed = screen.getByRole("button", { name: "Publication: Social media, Print media" });
    expect(mixed).toHaveClass("badge-warning");
    expect(mixed.className).not.toMatch(/destructive|badge-danger/);
    expect(screen.queryByText(/Facebook|Instagram|TikTok/)).not.toBeInTheDocument();

    rerender(<MediaConsentBadge social={false} web={false} print={false} />);
    const none = screen.getByRole("button", { name: "Publication: None allowed" });
    expect(none).toHaveClass("bg-transparent");
    expect(none.className).not.toMatch(/badge-success|badge-warning|destructive/);
  });
});
