import { render, screen } from "@testing-library/react";

import { ScheduledLicensesNote } from "@/components/ltf-finance/scheduled-licenses-note";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: { year?: number; count?: number }) =>
    values ? `${key} ${values.year} ${values.count}` : key,
}));

describe("Scheduled licenses note", () => {
  it("shows the calm line when a future year has prepaid licenses", () => {
    render(
      <ScheduledLicensesNote
        years={[{ year: 2027, count: 3 }]}
        href="/en/dashboard/ltf-finance/orders?issue=scheduled_licenses"
      />,
    );
    const note = screen.getByText(/scheduledLicensesLine 2027 3/);
    expect(note.closest("[data-severity]")?.className).toContain("badge-info");
    expect(note.closest("[data-severity]")?.className).not.toContain("badge-warning");
    const link = screen.getByRole("link", { name: "scheduledLicensesLink" });
    expect(link).toHaveAttribute("href", "/en/dashboard/ltf-finance/orders?issue=scheduled_licenses");
    expect(link).toHaveAttribute("data-variant", "outline");
    expect(link).toHaveAttribute("data-size", "default");
    expect(link.className).toContain("text-sm");
    expect(link.className).toContain("font-medium");
    expect(link.className).toContain("bg-surface");
  });

  it("stays hidden when the count is zero", () => {
    const { container } = render(<ScheduledLicensesNote years={[{ year: 2027, count: 0 }]} href="/licenses" />);
    expect(container).toBeEmptyDOMElement();
  });
});
