import { fireEvent, render, screen } from "@testing-library/react";

import { LicenseStatusMark } from "@/components/licenses/license-status-mark";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: { date?: string }) =>
    values?.date ? `${key} ${values.date}` : key,
}));

describe("Scheduled license badge", () => {
  it("shows Scheduled and the activation date on hover and click", () => {
    render(
      <LicenseStatusMark
        status="pending"
        displayStatus="scheduled"
        scheduledOn="2027-01-01"
        label="Pending"
        tone="warning"
      />,
    );
    expect(screen.getByText("statusScheduled")).toBeInTheDocument();
    expect(screen.queryByText("Pending")).not.toBeInTheDocument();
    const about = screen.getByRole("button", { name: "licenseAutoActivates 01.01.2027" });
    fireEvent.mouseEnter(about);
    expect(screen.getByRole("tooltip")).toHaveTextContent("licenseAutoActivates 01.01.2027");
    fireEvent.click(about);
    expect(screen.getByRole("tooltip")).toHaveTextContent("licenseAutoActivates 01.01.2027");
  });

  it("keeps a pending license that is not scheduled as Pending", () => {
    render(
      <LicenseStatusMark status="pending" displayStatus="pending" label="Pending" tone="warning" />,
    );
    expect(screen.getByText("Pending")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /licenseAutoActivates/ })).not.toBeInTheDocument();
  });

  it("shows Investigation and Competing prohibited beside the license status", () => {
    render(
      <LicenseStatusMark
        status="active"
        displayStatus="active"
        label="Active"
        tone="success"
        underInvestigation
      />,
    );
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByText("investigationBadge")).toBeInTheDocument();
    const about = screen.getByRole("button", { name: "investigationNote" });
    fireEvent.mouseEnter(about);
    expect(screen.getByRole("tooltip")).toHaveTextContent("investigationNote");
    fireEvent.click(about);
    expect(screen.getByRole("tooltip")).toHaveTextContent("investigationNote");
  });

  it("shows the sanction end date beside a suspended license", () => {
    render(
      <LicenseStatusMark
        status="suspended"
        displayStatus="suspended"
        label="Suspended"
        tone="danger"
        sanctionUntil="2026-12-31"
      />,
    );
    expect(screen.getByText("Suspended")).toBeInTheDocument();
    const about = screen.getByRole("button", { name: "sanctionUntil 31.12.2026" });
    fireEvent.mouseEnter(about);
    expect(screen.getByRole("tooltip")).toHaveTextContent("sanctionUntil 31.12.2026");
  });

  it("shows until lifted by LTF for an open-ended ban", () => {
    render(
      <LicenseStatusMark
        status="revoked"
        displayStatus="revoked"
        label="Revoked"
        tone="danger"
        sanctionOpenEnded
      />,
    );
    const about = screen.getByRole("button", { name: "sanctionUntilLifted" });
    fireEvent.mouseEnter(about);
    expect(screen.getByRole("tooltip")).toHaveTextContent("sanctionUntilLifted");
  });
});
