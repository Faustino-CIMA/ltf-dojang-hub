import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { DisciplinaryCasesDesk } from "@/components/disciplinary/disciplinary-cases-desk";
import {
  getDisciplinarySettings,
  listDisciplinaryCases,
  listDisciplinaryClubs,
  searchDisciplinaryMembers,
} from "@/lib/disciplinary-api";

jest.mock("next-intl", () => {
  const translate = (key: string) => key;
  return {
    useTranslations: () => translate,
    useLocale: () => "en",
  };
});

jest.mock("@/lib/disciplinary-api", () => ({
  listDisciplinaryCases: jest.fn(),
  getDisciplinaryCase: jest.fn(),
  getDisciplinarySettings: jest.fn(),
  searchDisciplinaryMembers: jest.fn(),
  listDisciplinaryClubs: jest.fn(),
  createDisciplinaryDraft: jest.fn(),
  notifyDisciplinaryCase: jest.fn(),
  recordDisciplinaryDefense: jest.fn(),
  recordDisciplinaryDecision: jest.fn(),
  recordDisciplinaryAppeal: jest.fn(),
  recordDisciplinaryAppealDecision: jest.fn(),
  liftDisciplinarySanction: jest.fn(),
  closeDisciplinaryCase: jest.fn(),
  withdrawDisciplinaryCase: jest.fn(),
  downloadDisciplinaryDocument: jest.fn(),
  uploadDisciplinaryEvidence: jest.fn(),
}));

const list = listDisciplinaryCases as jest.MockedFunction<typeof listDisciplinaryCases>;
const settings = getDisciplinarySettings as jest.MockedFunction<typeof getDisciplinarySettings>;
const search = searchDisciplinaryMembers as jest.MockedFunction<typeof searchDisciplinaryMembers>;
const clubs = listDisciplinaryClubs as jest.MockedFunction<typeof listDisciplinaryClubs>;

describe("Disciplinary cases desk", () => {
  beforeEach(() => {
    settings.mockResolvedValue({
      defense_days: 14,
      revocation_ban_days: 90,
      appeal_days: 14,
      current_regulation_id: null,
      regulations: [],
    });
    search.mockResolvedValue([]);
    clubs.mockResolvedValue([{ id: 2, name: "Example Dojang" }]);
    list.mockResolvedValue([
      {
        id: 4,
        kind: "disciplinary",
        status: "defense_open",
        subject_member: 9,
        subject_name: "KELLER Lea",
        subject_club: 2,
        subject_club_name: "Example Dojang",
        proposed_sanction: "suspension",
        suspend_immediately: false,
        auto_suspend_after_defense: false,
        defense_due_on: "2026-12-31",
        opened_at: "2026-12-17T10:00:00Z",
      },
    ]);
  });

  it("lists a case and offers a draft on the operator desk", async () => {
    render(<DisciplinaryCasesDesk mode="operator" />);
    expect(await screen.findByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "openDraft" })).toBeInTheDocument();
    expect(screen.getByText("31.12.2026")).toBeInTheDocument();
  });

  it("hides draft creation for a club committee reader", async () => {
    render(<DisciplinaryCasesDesk mode="committee" />);
    expect(await screen.findByText("KELLER Lea")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "openDraft" })).not.toBeInTheDocument();
  });

  it("shows an empty state when this desk has no case", async () => {
    list.mockResolvedValue([]);
    render(<DisciplinaryCasesDesk mode="committee" />);
    expect(await screen.findByText("emptyTitle")).toBeInTheDocument();
    expect(screen.getByText("emptySubtitle")).toBeInTheDocument();
  });

  it("opens the draft panel from the operator desk", async () => {
    render(<DisciplinaryCasesDesk mode="operator" />);
    await screen.findByText("KELLER Lea");
    fireEvent.click(screen.getByRole("button", { name: "openDraft" }));
    await waitFor(() => {
      expect(screen.getByText("saveDraft")).toBeInTheDocument();
    });
    expect(screen.getByLabelText("club")).toBeInTheDocument();
  });

  it("warns on the draft when the chosen member has no social security number", async () => {
    search.mockResolvedValue([
      {
        id: 9,
        name: "KELLER Lea",
        club_id: 2,
        club_name: "Example Dojang",
        ssn_missing: true,
      },
    ]);
    render(<DisciplinaryCasesDesk mode="operator" />);
    await screen.findByText("KELLER Lea");
    fireEvent.click(screen.getByRole("button", { name: "openDraft" }));
    fireEvent.click(await screen.findByRole("button", { name: "KELLER Lea · Example Dojang" }));
    expect(await screen.findByText("ssnMissing")).toBeInTheDocument();
  });
});
