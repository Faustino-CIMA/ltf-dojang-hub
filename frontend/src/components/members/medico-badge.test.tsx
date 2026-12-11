import { render, screen } from "@testing-library/react";

import { MedicoBadge } from "./medico-badge";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) => {
    if (key === "medicoBadge") return "Médico-sportif";
    if (key === "medicoBadgeExam") return `Examined on ${values?.date}.`;
    if (key === "medicoBadgeYear") return `Re-exam year ${values?.year}.`;
    return key;
  },
}));

jest.mock("@/lib/date-display", () => ({
  formatDisplayDate: (value: string) => (value === "2026-03-02" ? "02.03.2026" : value),
}));

const FORBIDDEN = /Apte|Inapte|expired|Digit/i;

describe("MedicoBadge", () => {
  it("paints the four states and never uses a medical word", () => {
    const { rerender } = render(<MedicoBadge colour="outline" />);
    const outline = screen.getByLabelText("Médico-sportif");
    expect(outline).toHaveStyle({ background: "#ffffff", borderColor: "#cbd5e1", color: "#64748b" });
    expect(outline).toHaveTextContent("Médico-sportif");

    rerender(<MedicoBadge colour="green" examinedOn="2026-03-02" reexamYear={2027} />);
    const green = screen.getByLabelText("Médico-sportif Examined on 02.03.2026. Re-exam year 2027.");
    expect(green).toHaveStyle({ background: "#ecfdf5", color: "#047857" });
    expect(green).toHaveAttribute("data-medico", "green");

    rerender(<MedicoBadge colour="amber" />);
    expect(screen.getByLabelText("Médico-sportif")).toHaveStyle({ background: "#fffbeb", color: "#b45309" });

    rerender(<MedicoBadge colour="red" />);
    const red = screen.getByLabelText("Médico-sportif");
    expect(red).toHaveStyle({ background: "#fef2f2", borderColor: "#fecaca", color: "#b91c1c" });
    expect(red.textContent).not.toMatch(FORBIDDEN);
  });

  it("keeps the compact icon free of medical words", () => {
    render(<MedicoBadge compact colour="outline" examinedOn="2026-03-02" />);
    const icon = screen.getByLabelText("Médico-sportif Examined on 02.03.2026.");
    expect(icon).toHaveAttribute("data-medico", "outline");
    expect(icon.textContent).not.toMatch(FORBIDDEN);
    expect(screen.queryByText("Médico-sportif")).not.toBeInTheDocument();
  });
});
