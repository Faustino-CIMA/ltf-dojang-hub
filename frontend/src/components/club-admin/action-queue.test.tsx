import { fireEvent, render, screen } from "@testing-library/react";

import { ActionQueue, AttentionRow, OverviewRefresh } from "@/components/club-admin/action-queue";
import { WelcomeOverview } from "@/components/welcome-overview";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

describe("Overview attention rows", () => {
  it("paints info, warning, and critical rows and uses the shared outline button", () => {
    render(
      <ActionQueue
        title="Action queue"
        emptyLabel="All clear"
        openLabel="Open"
        items={[
          { id: "info", label: "Missing id", severity: "info", href: "/info", count: 1 },
          { id: "warning", label: "Expiring", severity: "warning", href: "/warning", count: 2 },
          { id: "critical", label: "No licence", severity: "critical", href: "/critical", count: 3 },
        ]}
        footer={<OverviewRefresh label="Last refresh" action="Refresh" busyLabel="Refreshing" busy={false} onRefresh={() => undefined} />}
      />,
    );
    expect(screen.getByText("Missing id").closest("[data-severity]")?.className).toContain("badge-info");
    expect(screen.getByText("Expiring").closest("[data-severity]")?.className).toContain("badge-warning");
    expect(screen.getByText("No licence").closest("[data-severity]")?.className).toContain("badge-danger");
    expect(document.querySelector("[data-severity='info'] .bg-link")).toBeTruthy();
    expect(document.querySelector("[data-severity='warning'] .bg-warning")).toBeTruthy();
    expect(document.querySelector("[data-severity='critical'] .bg-destructive")).toBeTruthy();
    const open = screen.getAllByRole("link", { name: "Open" });
    expect(open).toHaveLength(3);
    open.forEach((link) => {
      expect(link).toHaveAttribute("data-variant", "outline");
      expect(link).toHaveAttribute("data-size", "default");
      expect(link.className).toContain("text-sm");
      expect(link.className).toContain("font-medium");
      expect(link.className).toContain("bg-surface");
      expect(link.className).toContain("border-border");
    });
    const card = screen.getByRole("heading", { name: "Action queue" }).closest("section");
    expect(card?.className).toContain("p-3");
    const refresh = screen.getByRole("button", { name: "Refresh" });
    expect(refresh).toHaveAttribute("data-variant", "outline");
    expect(card?.contains(refresh)).toBe(true);
    expect(open[0].compareDocumentPosition(refresh) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("Missing license number note", () => {
  it("keeps the member names and adds the generation note", () => {
    render(
      <AttentionRow
        label="2 members are missing an LTF license number"
        detail="KELLER Lea"
        note="Assigned automatically when a license is ordered."
        href="/members"
        actionLabel="Open"
        severity="info"
      />,
    );
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.getByText("Assigned automatically when a license is ordered.")).toBeInTheDocument();
  });
});

describe("Welcome overview attention", () => {
  it("puts Refresh under the severity rows", () => {
    const onRefresh = jest.fn();
    render(
      <WelcomeOverview
        eyebrow="LTF"
        firstName="Lea"
        dateLabel="Sunday"
        tiles={[]}
        attention={[
          { id: "expiring", label: "Expiring", href: "/licenses", severity: "warning" },
          { id: "missing-id", label: "Missing id", href: "/members", severity: "info" },
        ]}
        isLoading={false}
        errorMessage={null}
        onDismissError={() => undefined}
        footer={<OverviewRefresh label="Last refresh" action="Refresh" busyLabel="Refreshing" busy={false} onRefresh={onRefresh} />}
      />,
    );
    const card = screen.getByRole("heading", { name: "welcomeAttention" }).closest("section");
    expect(card?.className).toContain("p-3");
    expect(screen.getByText("Expiring").closest("[data-severity]")?.getAttribute("data-severity")).toBe("warning");
    expect(screen.getByText("Missing id").closest("[data-severity]")?.getAttribute("data-severity")).toBe("info");
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    expect(onRefresh).toHaveBeenCalled();
    expect(card?.contains(screen.getByRole("button", { name: "Refresh" }))).toBe(true);
  });
});
