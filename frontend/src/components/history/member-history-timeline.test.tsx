import { act, fireEvent, render, screen } from "@testing-library/react";

import { MemberHistoryTimeline } from "./member-history-timeline";

const STATUS_LABELS: Record<string, string> = {
  statusPending: "Pending",
  statusActive: "Active",
  statusExpired: "Expired",
  statusRevoked: "Revoked",
  statusSuspended: "Suspended",
  statusCancelled: "Cancelled",
};

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => STATUS_LABELS[key] ?? key,
}));

describe("MemberHistoryTimeline", () => {
  const baseProps = {
    licenseTitle: "Licenses",
    gradeTitle: "Grades",
    emptyLabel: "No history entries yet.",
    licenseYearLabel: "Year",
    licenseTypeLabel: "License type",
    licenseStatusLabel: "Status",
    licenseStartLabel: "Starts",
    licenseExpiresLabel: "Expires",
    licenseIssuedLabel: "Issued",
    gradeDateLabel: "Date",
    gradeLabel: "Grade",
    gradeIssuedByLabel: "Issued by",
    licenseHistory: [],
    gradeHistory: [],
  };

  it("renders empty states", () => {
    render(<MemberHistoryTimeline {...baseProps} />);
    expect(screen.getAllByText("No history entries yet.").length).toBeGreaterThan(0);
  });

  it("shows Expired when a license was active and later expired", () => {
    render(
      <MemberHistoryTimeline
        {...baseProps}
        visibleSection="licenses"
        licenseHistory={[
          {
            id: 11,
            member: 1,
            license: 40,
            club: 1,
            order: null,
            payment: null,
            actor: null,
            event_type: "issued",
            event_at: "2026-11-20T00:00:00Z",
            reason: "Created",
            metadata: {},
            license_year: 2026,
            status_before: "",
            status_after: "active",
            license_status: "expired",
            license_start_date: "2026-11-20",
            license_end_date: "2026-12-31",
            license_issued_at: "2026-11-20T00:00:00Z",
            display_status: "expired",
            club_name_snapshot: "Club",
            license_type_name: "Semi",
            created_at: "2026-11-20T00:00:00Z",
          },
          {
            id: 12,
            member: 1,
            license: 40,
            club: 1,
            order: null,
            payment: null,
            actor: null,
            event_type: "expired",
            event_at: "2027-01-01T00:00:00Z",
            reason: "Automatic expiry reconciliation task.",
            metadata: {},
            license_year: 2026,
            status_before: "active",
            status_after: "expired",
            license_status: "expired",
            license_start_date: "2026-11-20",
            license_end_date: "2026-12-31",
            license_issued_at: "2026-11-20T00:00:00Z",
            display_status: "expired",
            club_name_snapshot: "Club",
            license_type_name: "Semi",
            created_at: "2027-01-01T00:00:00Z",
          },
        ]}
      />
    );
    expect(screen.getByText("Semi")).toBeInTheDocument();
    expect(screen.getByText("Expired")).toBeInTheDocument();
    expect(screen.queryByText("Active")).toBeNull();
    expect(screen.getAllByText("Semi")).toHaveLength(1);
  });

  it("shows two licenses from the same year as two rows", () => {
    render(
      <MemberHistoryTimeline
        {...baseProps}
        visibleSection="licenses"
        licenseHistory={[
          {
            id: 21,
            member: 1,
            license: 51,
            club: 1,
            order: null,
            payment: null,
            actor: null,
            event_type: "issued",
            event_at: "2026-01-01T00:00:00Z",
            reason: "Created",
            metadata: {},
            license_year: 2026,
            status_before: "",
            status_after: "expired",
            license_status: "expired",
            license_start_date: "2026-01-01",
            license_end_date: "2026-12-31",
            display_status: "expired",
            club_name_snapshot: "Club",
            license_type_name: "Annual",
            created_at: "2026-01-01T00:00:00Z",
          },
          {
            id: 22,
            member: 1,
            license: 52,
            club: 1,
            order: null,
            payment: null,
            actor: null,
            event_type: "issued",
            event_at: "2026-11-20T00:00:00Z",
            reason: "Created",
            metadata: {},
            license_year: 2026,
            status_before: "",
            status_after: "expired",
            license_status: "expired",
            license_start_date: "2026-11-20",
            license_end_date: "2026-12-31",
            display_status: "expired",
            club_name_snapshot: "Club",
            license_type_name: "Semi",
            created_at: "2026-11-20T00:00:00Z",
          },
        ]}
      />
    );
    expect(screen.getByText("Annual")).toBeInTheDocument();
    expect(screen.getByText("Semi")).toBeInTheDocument();
    expect(screen.getAllByText("2026")).toHaveLength(2);
  });

  it("shows Suspended for a suspended license", () => {
    render(
      <MemberHistoryTimeline
        {...baseProps}
        visibleSection="licenses"
        licenseHistory={[
          {
            id: 31,
            member: 1,
            license: 61,
            club: 1,
            order: null,
            payment: null,
            actor: null,
            event_type: "issued",
            event_at: "2027-01-01T00:00:00Z",
            reason: "Created",
            metadata: {},
            license_year: 2027,
            status_before: "",
            status_after: "active",
            license_status: "suspended",
            license_start_date: "2027-01-01",
            license_end_date: "2027-12-31",
            display_status: "suspended",
            club_name_snapshot: "Club",
            license_type_name: "Annual",
            created_at: "2027-01-01T00:00:00Z",
          },
        ]}
      />
    );
    expect(screen.getByText("Suspended")).toBeInTheDocument();
    expect(screen.queryByText("Active")).toBeNull();
  });

  it("renders history table rows", () => {
    render(
      <MemberHistoryTimeline
        {...baseProps}
        licenseHistory={[
          {
            id: 1,
            member: 1,
            license: 1,
            club: 1,
            order: null,
            payment: null,
            actor: null,
            event_type: "issued",
            event_at: "2026-01-01T00:00:00Z",
            reason: "Created",
            metadata: {},
            license_year: 2026,
            status_before: "",
            status_after: "pending",
            club_name_snapshot: "Club",
            license_type_name: "Athlete",
            created_at: "2026-01-01T00:00:00Z",
          },
        ]}
        gradeHistory={[
          {
            id: 1,
            member: 1,
            club: 1,
            examiner_user: null,
            from_grade: "8th Kup",
            to_grade: "7th Kup",
            promotion_date: "2026-02-01",
            exam_date: null,
            proof_ref: "",
            notes: "Good exam",
            created_by: "Club",
            metadata: {},
            created_at: "2026-02-01T00:00:00Z",
          },
        ]}
      />
    );
    expect(screen.getByText("2026")).toBeInTheDocument();
    expect(screen.getByText("Athlete")).toBeInTheDocument();
    expect(screen.getByText("7th Kup")).toBeInTheDocument();
    expect(screen.getAllByText("Club").length).toBeGreaterThan(0);
  });

  it("shows No club on a license that has no club", () => {
    render(
      <MemberHistoryTimeline
        {...baseProps}
        visibleSection="licenses"
        licenseHistory={[
          {
            id: 2,
            member: 1,
            license: 2,
            club: null,
            order: null,
            payment: null,
            actor: null,
            event_type: "issued",
            event_at: "2026-03-01T00:00:00Z",
            reason: "LTF staff license issued without an invoice.",
            metadata: {},
            license_year: 2026,
            status_before: "",
            status_after: "active",
            club_name_snapshot: "",
            license_type_name: "Federation",
            created_at: "2026-03-01T00:00:00Z",
          },
        ]}
        gradeHistory={[]}
      />
    );
    expect(screen.getByText("noClub")).toBeInTheDocument();
    expect(screen.queryByText("unknownClub")).toBeNull();
    expect(screen.queryByText("LTF")).toBeNull();
  });

  it("can show only the licenses or grades section", () => {
    const historyProps = {
      ...baseProps,
      licenseHistory: [
        {
          id: 1,
          member: 1,
          license: 1,
          club: 1,
          order: null,
          payment: null,
          actor: null,
          event_type: "issued" as const,
          event_at: "2026-01-01T00:00:00Z",
          reason: "Created",
          metadata: {},
          license_year: 2026,
          status_before: "",
          status_after: "pending",
          club_name_snapshot: "Club",
          license_type_name: "Athlete",
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      gradeHistory: [
        {
          id: 1,
          member: 1,
          club: 1,
          examiner_user: null,
          from_grade: "8th Kup",
          to_grade: "7th Kup",
          promotion_date: "2026-02-01",
          exam_date: null,
          proof_ref: "",
          notes: "Good exam",
          created_by: "Club",
          metadata: {},
          created_at: "2026-02-01T00:00:00Z",
        },
      ],
    };

    const { rerender } = render(<MemberHistoryTimeline {...historyProps} visibleSection="licenses" />);
    expect(screen.getByText("Athlete")).toBeInTheDocument();
    expect(screen.queryByText("7th Kup")).not.toBeInTheDocument();
    expect(screen.queryByText("Licenses")).not.toBeInTheDocument();

    rerender(<MemberHistoryTimeline {...historyProps} visibleSection="grades" />);
    expect(screen.getByText("7th Kup")).toBeInTheDocument();
    expect(screen.queryByText("Athlete")).not.toBeInTheDocument();
    expect(screen.queryByText("Grades")).not.toBeInTheDocument();
  });

  it("submits add grade form", async () => {
    const onPromote = jest.fn(async () => {});
    render(
      <MemberHistoryTimeline
        {...baseProps}
        onPromote={onPromote}
        addGradeAriaLabel="Add grade"
        gradeFormTitle="Add grade promotion"
        promoteToGradeLabel="New grade"
        promoteDateLabel="Promotion date"
        issuedByLabel="Issued by"
        issuedByClubOption="Club"
        issuedByLtfOption="LTF"
        issuedByOtherOption="Other"
        issuedByOtherPlaceholder="Enter issuer name"
        promoteSubmitLabel="Save promotion"
        cancelLabel="Cancel"
      />
    );

    fireEvent.click(screen.getByLabelText("Add grade"));
    fireEvent.click(screen.getByRole("button", { name: "New grade" }));
    fireEvent.click(screen.getByRole("option", { name: "1st Dan" }));
    await act(async () => {
      fireEvent.click(screen.getByText("Save promotion"));
    });

    expect(onPromote).toHaveBeenCalledTimes(1);
    expect(onPromote).toHaveBeenCalledWith(
      expect.objectContaining({ to_grade: "1st Dan", created_by: "Club" })
    );
  });

  it("does not add unofficial history grades to the dropdown", () => {
    render(
      <MemberHistoryTimeline
        {...baseProps}
        onPromote={jest.fn(async () => {})}
        addGradeAriaLabel="Add grade"
        promoteToGradeLabel="New grade"
        gradeHistory={[
          {
            id: 1,
            member: 1,
            club: 1,
            examiner_user: null,
            from_grade: "1st Kup",
            to_grade: "DAN 1",
            promotion_date: "2026-02-01",
            exam_date: null,
            proof_ref: "",
            notes: "",
            created_by: "Club",
            metadata: {},
            created_at: "2026-02-01T00:00:00Z",
          },
        ]}
      />
    );

    fireEvent.click(screen.getByLabelText("Add grade"));
    fireEvent.click(screen.getByRole("button", { name: "New grade" }));
    expect(screen.queryByRole("option", { name: "DAN 1" })).not.toBeInTheDocument();
    expect(screen.getByRole("option", { name: "1st Dan" })).toBeInTheDocument();
  });

  it("deletes the selected grade after confirmation", async () => {
    const onDeleteGrade = jest.fn(async () => {});
    render(
      <MemberHistoryTimeline
        {...baseProps}
        onDeleteGrade={onDeleteGrade}
        deleteGradeAriaLabel="Delete grade"
        deleteGradeTitle="Delete grade"
        deleteGradeDescription="You are about to delete this grade promotion."
        deleteConfirmLabel="Delete"
        cancelLabel="Cancel"
        gradeHistory={[
          {
            id: 7,
            member: 1,
            club: 1,
            examiner_user: null,
            from_grade: "8th Kup",
            to_grade: "7th Kup",
            promotion_date: "2026-02-01",
            exam_date: null,
            proof_ref: "",
            notes: "",
            created_by: "Club",
            metadata: {},
            created_at: "2026-02-01T00:00:00Z",
          },
        ]}
      />
    );

    fireEvent.click(screen.getByLabelText("Select grade 7th Kup"));
    fireEvent.click(screen.getByLabelText("Delete grade"));
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    });

    expect(onDeleteGrade).toHaveBeenCalledTimes(1);
    expect(onDeleteGrade).toHaveBeenCalledWith(7);
  });

  it("formats the page label with the current and total page", () => {
    const licenseHistory = Array.from({ length: 6 }, (_, index) => ({
      id: index + 1,
      member: 1,
      license: index + 1,
      club: 1,
      order: null,
      payment: null,
      actor: null,
      event_type: "issued" as const,
      event_at: `2026-0${index + 1}-01T00:00:00Z`,
      reason: "Created",
      metadata: {},
      license_year: 2020 + index,
      status_before: "",
      status_after: "active",
      club_name_snapshot: "Club",
      license_type_name: `Type ${index + 1}`,
      created_at: `2026-0${index + 1}-01T00:00:00Z`,
    }));

    render(
      <MemberHistoryTimeline
        {...baseProps}
        visibleSection="licenses"
        previousPageLabel="Previous"
        nextPageLabel="Next"
        pageLabel={(current, total) => `Page ${current} of ${total}`}
        licenseHistory={licenseHistory}
      />
    );

    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    expect(screen.getByText("2025")).toBeInTheDocument();
    expect(screen.queryByText("2020")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
    expect(screen.getByText("2020")).toBeInTheDocument();
    expect(screen.queryByText("2025")).not.toBeInTheDocument();
  });
});
