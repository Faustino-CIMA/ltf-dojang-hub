import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import de from "../../messages/de.json";
import en from "../../messages/en.json";
import fr from "../../messages/fr.json";
import lb from "../../messages/lb.json";

import { EnrolmentDocuments } from "./enrolment-documents";

const listEnrolmentDocuments = jest.fn();
const approveEnrolment = jest.fn();
const withdrawEnrolment = jest.fn();
const downloadEnrolmentPdf = jest.fn();

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  listEnrolmentDocuments: (...args: unknown[]) => listEnrolmentDocuments(...args),
  approveEnrolment: (...args: unknown[]) => approveEnrolment(...args),
  withdrawEnrolment: (...args: unknown[]) => withdrawEnrolment(...args),
  downloadEnrolmentPdf: (...args: unknown[]) => downloadEnrolmentPdf(...args),
}));

const waiting = {
  can_approve: true,
  pending: [{ id: 7, last_name: "Keller", first_name: "Lea", enrolled: "2026-12-03" }],
  enrolments: [],
};

const filed = {
  can_approve: true,
  pending: [],
  enrolments: [
    {
      id: 7,
      last_name: "Keller",
      first_name: "Lea",
      enrolled: "2026-12-03",
      approved: "2026-12-07",
      status: "approved",
    },
    {
      id: 8,
      last_name: "Mixed",
      first_name: "Cal",
      enrolled: "2026-11-02",
      approved: "2026-11-03",
      status: "withdrawn",
    },
  ],
};

describe("enrolment document labels", () => {
  it("uses the spec names in English, French, German, and Luxembourgish", () => {
    expect(en.ClubAdmin.navDocuments).toBe("Documents");
    expect(fr.ClubAdmin.navDocuments).toBe("Documents");
    expect(de.ClubAdmin.navDocuments).toBe("Dokumente");
    expect(lb.ClubAdmin.navDocuments).toBe("Dokumenter");
    expect(en.ClubAdmin.documentsEnrolmentsTab).toBe("Enrolments");
    expect(fr.ClubAdmin.documentsEnrolmentsTab).toBe("Adhésions");
    expect(de.ClubAdmin.documentsEnrolmentsTab).toBe("Aufnahmen");
    expect(lb.ClubAdmin.documentsEnrolmentsTab).toBe("Bäitrittsformulairen");
    expect(en.ClubAdmin.documentsHint).toContain("does not email");
    expect(fr.ClubAdmin.documentsHint).toContain("n'envoie pas");
    expect(de.ClubAdmin.documentsHint).toContain("nicht per E-Mail");
    expect(lb.ClubAdmin.documentsHint).toContain("net per E-Mail");
    expect(en.ClubAdmin.documentsApplicants).toBe("New members");
    expect(fr.ClubAdmin.documentsApplicants).toBe("Nouveaux membres");
    expect(de.ClubAdmin.documentsApplicants).toBe("Neue Mitglieder");
    expect(lb.ClubAdmin.documentsApplicants).toBe("Nei Memberen");
    expect(en.ClubAdmin.documentsGuardian).toBe("Legal guardian");
    expect(fr.ClubAdmin.documentsGuardian).toBe("Responsable légal");
    expect(de.ClubAdmin.documentsGuardian).toBe("Sorgeberechtigte Person");
    expect(lb.ClubAdmin.documentsGuardian).toBe("Gesetzleche Vertrieder");
    expect(en.ClubAdmin.documentsFamilyWillCreate).toBe("A new family named {name} will be created.");
    expect(fr.ClubAdmin.documentsFamilyWillCreate).toBe("Une nouvelle famille nommée {name} sera créée.");
    expect(de.ClubAdmin.documentsFamilyWillCreate).toBe("Eine neue Familie mit dem Namen {name} wird angelegt.");
    expect(lb.ClubAdmin.documentsFamilyWillCreate).toBe("Eng nei Famill mam Numm {name} gëtt ugeluecht.");
    expect(en.ClubAdmin.documentsApprovedFamily).toContain("{name}");
    expect(fr.ClubAdmin.documentsApprovedFamilyUsed).toContain("{name}");
    expect(de.ClubAdmin.documentsApprovedFamily).toContain("{name}");
    expect(lb.ClubAdmin.documentsApprovedFamilyUsed).toContain("{name}");
  });
});

describe("EnrolmentDocuments", () => {
  beforeEach(() => {
    listEnrolmentDocuments.mockReset();
    approveEnrolment.mockReset();
    withdrawEnrolment.mockReset();
    downloadEnrolmentPdf.mockReset();
  });

  it("shows a waiting adult and the no-email hint when nothing has been filed", async () => {
    listEnrolmentDocuments.mockResolvedValue(waiting);
    render(<EnrolmentDocuments clubId={4} />);
    expect(await screen.findByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "documentsApplicants" })).toBeInTheDocument();
    expect(screen.queryByText(/documentsGuardian/)).not.toBeInTheDocument();
    expect(screen.getByText("03.12.2026")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "documentsApprove" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "documentsEnrolmentsTab" })).toBeInTheDocument();
    expect(screen.getByText("documentsEmpty")).toBeInTheDocument();
    expect(screen.getAllByText("documentsHint").length).toBeGreaterThan(1);
    expect(screen.getAllByRole("table")).toHaveLength(1);
    expect(screen.getByRole("table").className).toContain("min-w-[40rem]");
  });

  it("approves, then undoes only after a confirm, and marks a withdrawn file", async () => {
    listEnrolmentDocuments.mockResolvedValue(filed);
    approveEnrolment.mockResolvedValue({ id: 7, status: "approved" });
    withdrawEnrolment.mockResolvedValue({ id: 7, status: "withdrawn" });
    downloadEnrolmentPdf.mockResolvedValue(undefined);
    render(<EnrolmentDocuments clubId={4} />);
    expect(await screen.findByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.getByText("07.12.2026")).toBeInTheDocument();
    expect(screen.getByText("MIXED Cal")).toBeInTheDocument();
    expect(screen.getByText("documentsWithdrawn")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "documentsDownload" })).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "documentsUndo" })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: "documentsApprove" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "documentsUndo" }));
    expect(await screen.findByRole("heading", { name: "documentsUndoTitle" })).toBeInTheDocument();
    expect(withdrawEnrolment).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "documentsUndoConfirm" }));
    await waitFor(() => expect(withdrawEnrolment).toHaveBeenCalledWith(4, 7));
    expect(await screen.findByText("documentsWithdrawnDone")).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByRole("button", { name: "documentsDownload" })[0]).not.toBeDisabled());

    fireEvent.click(screen.getAllByRole("button", { name: "documentsDownload" })[0]);
    await waitFor(() => expect(downloadEnrolmentPdf).toHaveBeenCalledWith(4, 7));
  });

  it("hides the decision buttons from a coach and translates a missing key", async () => {
    listEnrolmentDocuments.mockResolvedValue({ ...filed, can_approve: false, pending: waiting.pending });
    render(<EnrolmentDocuments clubId={4} />);
    expect(await screen.findByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "documentsApprove" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "documentsUndo" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "documentsDownload" })).toHaveLength(2);
    expect(screen.queryByText("documentsPendingTitle")).not.toBeInTheDocument();

    listEnrolmentDocuments.mockResolvedValue(waiting);
    approveEnrolment.mockRejectedValue(new Error("fernet_missing"));
    render(<EnrolmentDocuments clubId={9} />);
    fireEvent.click(await screen.findByRole("button", { name: "documentsApprove" }));
    expect(await screen.findByText("documentsErrorFernet")).toBeInTheDocument();
  });

  it("opens a child family in the side panel and sends the chosen fee", async () => {
    listEnrolmentDocuments.mockResolvedValue({
      can_approve: true,
      pending: [
        {
          id: 11,
          kind: "child",
          last_name: "Keller",
          first_name: "Lea",
          enrolled: "2026-12-07",
          also_joining: true,
          proposed_family_name: "KELLER",
          suggested_family_id: 3,
          children: [
            {
              last_name: "Keller",
              first_name: "Ada",
              date_of_birth: "2015-06-01",
              social_security_number: "•••••••••••••",
            },
          ],
          families: [{ id: 3, name: "KELLER" }],
          fees: [{ id: 9, name: "Youth", amount: "120.00" }],
        },
      ],
      enrolments: [],
    });
    approveEnrolment.mockResolvedValue({
      id: 11,
      status: "approved",
      family_name: "Costa household",
      family_created: true,
    });
    render(<EnrolmentDocuments clubId={4} />);
    fireEvent.click(await screen.findByRole("button", { name: "documentsApprove" }));
    expect(await screen.findByRole("heading", { name: "documentsChildTitle" })).toBeInTheDocument();
    expect(screen.getByLabelText("documentsFamilyName")).toHaveValue("KELLER");
    expect(screen.getByText("documentsFamilyWillCreate KELLER")).toBeInTheDocument();
    expect(screen.getByText("documentsFamilySuggested KELLER")).toBeInTheDocument();
    expect(screen.getAllByText("KELLER Ada").length).toBeGreaterThan(0);
    expect(screen.getByText(/01\.06\.2015/)).toBeInTheDocument();
    expect(screen.getByText(/•••••••••••••/)).toBeInTheDocument();
    expect(screen.getAllByText(/documentsGuardian: KELLER Lea/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/documentsAlsoJoining/).length).toBeGreaterThan(0);
    expect(approveEnrolment).not.toHaveBeenCalled();
    fireEvent.click(screen.getAllByRole("button", { name: "documentsApprove" })[1]);
    expect(screen.getByText("documentsFeeRequired")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("documentsFee"), { target: { value: "9" } });
    fireEvent.change(screen.getByLabelText("documentsFamilyName"), { target: { value: "  Costa household  " } });
    expect(screen.getByText("documentsFamilyWillCreate Costa household")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: "documentsApprove" })[1]);
    await waitFor(() =>
      expect(approveEnrolment).toHaveBeenCalledWith(4, 11, { fee_id: 9, family_name: "Costa household" }),
    );
    expect(await screen.findByText("documentsApprovedFamily Costa household")).toBeInTheDocument();
  });

  it("can leave the membership fee for later and keeps the reminder date", async () => {
    listEnrolmentDocuments.mockResolvedValue({
      can_approve: true,
      pending: [
        {
          id: 11,
          kind: "child",
          last_name: "Keller",
          first_name: "Lea",
          enrolled: "2026-12-07",
          also_joining: false,
          proposed_family_name: "KELLER",
          children: [
            {
              last_name: "Keller",
              first_name: "Ada",
              date_of_birth: "2015-06-01",
              social_security_number: "",
            },
          ],
          families: [],
          fees: [{ id: 9, name: "Youth", amount: "120.00" }],
          ask_fee: true,
        },
      ],
      enrolments: [],
    });
    approveEnrolment.mockResolvedValue({ id: 11, status: "approved", family_name: "KELLER", family_created: true });
    render(<EnrolmentDocuments clubId={4} />);
    fireEvent.click(await screen.findByRole("button", { name: "documentsApprove" }));
    fireEvent.change(await screen.findByLabelText("documentsFee"), { target: { value: "later" } });
    const date = (await screen.findByLabelText("documentsReminderDate", { exact: false })) as HTMLInputElement;
    expect(date.value).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    fireEvent.change(date, { target: { value: "2027-02-01" } });
    fireEvent.click(screen.getAllByRole("button", { name: "documentsApprove" })[1]);
    await waitFor(() =>
      expect(approveEnrolment).toHaveBeenCalledWith(4, 11, {
        decide_later: true,
        reminder_date: "2027-02-01",
        family_name: "KELLER",
      }),
    );
  });

  it("lists the children as the new members and keeps a guardian who is not joining off that list", async () => {
    listEnrolmentDocuments.mockResolvedValue({
      can_approve: true,
      pending: [
        {
          id: 12,
          kind: "child",
          last_name: "Keller",
          first_name: "Lea",
          enrolled: "2026-12-07",
          also_joining: false,
          children: [
            { last_name: "Keller", first_name: "Ada", date_of_birth: "2015-06-01", social_security_number: "" },
            { last_name: "Keller", first_name: "Bea", date_of_birth: "2017-03-04", social_security_number: "" },
          ],
          families: [],
          fees: [{ id: 9, name: "Youth", amount: "120.00" }],
        },
      ],
      enrolments: [],
    });
    render(<EnrolmentDocuments clubId={4} />);
    expect(await screen.findByText("KELLER Ada")).toBeInTheDocument();
    expect(screen.getByText("KELLER Bea")).toBeInTheDocument();
    expect(screen.getByText("documentsGuardian: KELLER Lea")).toBeInTheDocument();
    expect(screen.queryByText("KELLER Lea")).not.toBeInTheDocument();
    expect(screen.queryByText(/documentsAlsoJoining/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "documentsApprove" }));
    expect(await screen.findByRole("heading", { name: "documentsChildTitle" })).toBeInTheDocument();
    expect(screen.getAllByText("documentsApplicants").length).toBeGreaterThan(0);
    expect(screen.getAllByText("KELLER Ada").length).toBeGreaterThan(0);
    expect(screen.queryByText(/documentsAlsoJoining/)).not.toBeInTheDocument();
    expect(screen.getAllByText(/documentsGuardian: KELLER Lea/).length).toBeGreaterThan(0);
    expect(approveEnrolment).not.toHaveBeenCalled();
  });

  it("can add the children to an existing family in this club", async () => {
    listEnrolmentDocuments.mockResolvedValue({
      can_approve: true,
      pending: [
        {
          id: 11,
          kind: "child",
          last_name: "Keller",
          first_name: "Lea",
          enrolled: "2026-12-07",
          also_joining: false,
          proposed_family_name: "KELLER",
          children: [
            { last_name: "Keller", first_name: "Ada", date_of_birth: "2015-06-01", social_security_number: "" },
          ],
          families: [
            { id: 3, name: "KELLER" },
            { id: 8, name: "Costa" },
          ],
          fees: [{ id: 9, name: "Youth", amount: "120.00" }],
        },
      ],
      enrolments: [],
    });
    approveEnrolment.mockResolvedValue({ id: 11, status: "approved", family_name: "Costa", family_created: false });
    render(<EnrolmentDocuments clubId={4} />);
    fireEvent.click(await screen.findByRole("button", { name: "documentsApprove" }));
    fireEvent.click(await screen.findByRole("radio", { name: "documentsFamilyExisting" }));
    fireEvent.click(screen.getByRole("button", { name: "documentsFamilyChoose" }));
    fireEvent.change(screen.getByLabelText("documentsFamilySearch"), { target: { value: "cos" } });
    expect(screen.queryByRole("option", { name: "KELLER" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("option", { name: "Costa" }));
    expect(screen.getByText("documentsFamilyWillUse Costa")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("documentsFee"), { target: { value: "9" } });
    fireEvent.click(screen.getAllByRole("button", { name: "documentsApprove" })[1]);
    await waitFor(() => expect(approveEnrolment).toHaveBeenCalledWith(4, 11, { fee_id: 9, family_id: 8 }));
    expect(await screen.findByText("documentsApprovedFamilyUsed Costa")).toBeInTheDocument();
  });
});
