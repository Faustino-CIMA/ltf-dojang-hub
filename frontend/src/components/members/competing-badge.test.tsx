import { render, screen } from "@testing-library/react";

import { CompetingBadge } from "./competing-badge";

describe("CompetingBadge", () => {
  it("shows the labelled chip", () => {
    render(<CompetingBadge label="Competing" />);
    const badge = screen.getByText("Competing");
    expect(badge.closest("[data-competing]")).toHaveAttribute("data-competing", "true");
    expect(badge.closest("[data-competing]")?.className).toContain("badge-info");
    expect(badge.closest("[data-competing]")?.className).toContain("h-5");
  });

  it("keeps the compact icon labelled for a screen reader", () => {
    render(<CompetingBadge iconOnly label="Competing" />);
    expect(screen.getByText("Competing")).toHaveClass("sr-only");
    expect(screen.getByTitle("Competing")).toHaveAttribute("data-competing", "true");
  });
});
