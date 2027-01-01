import { render, screen } from "@testing-library/react";

import { DisciplinaryRespondForm } from "@/components/disciplinary/disciplinary-respond-form";
import type { DisciplinaryCaseDetail } from "@/lib/disciplinary-api";

jest.mock("next-intl", () => {
  const translate = (key: string) => key;
  return {
    useTranslations: () => translate,
    useLocale: () => "en",
  };
});

jest.mock("@/lib/disciplinary-api", () => ({
  downloadDisciplinaryDocument: jest.fn(),
  submitMyDisciplinaryAppeal: jest.fn(),
  submitMyDisciplinaryDefense: jest.fn(),
  submitTokenDisciplinaryAppeal: jest.fn(),
  submitTokenDisciplinaryDefense: jest.fn(),
}));

const detail: DisciplinaryCaseDetail = {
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
  summary: "Missed the bow at the Example Open.",
  defense_days: 14,
  revocation_ban_days: 90,
  revocation_ban_mode: "fixed",
  subject_ssn_missing: false,
  notified_at: "2026-12-17T10:00:00Z",
  defense_closed_at: null,
  decided_at: null,
  decision: "",
  decision_reason: "",
  suspension_starts_on: null,
  suspension_ends_on: null,
  revocation_ban_until: null,
  appeal_days: 14,
  appeal_due_on: null,
  appeal_decision: "",
  appeal_decision_reason: "",
  regulation_version: null,
  license: null,
  guardian_email_missing: false,
  lifted_at: null,
  lift_reason: "",
  documents: [],
  defense: null,
  appeal: null,
  subject_is_minor: false,
  defense_open: true,
  appeal_open: false,
  events: [],
};

describe("Disciplinary defense form", () => {
  it("shows the facts and a styled file picker while defense is open", () => {
    render(
      <DisciplinaryRespondForm
        detail={detail}
        downloadPrefix="/api/disciplinary/my-cases/4/documents"
        onChanged={() => undefined}
      />,
    );
    expect(screen.getByText("Missed the bow at the Example Open.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "chooseFile" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "submitDefense" })).toBeInTheDocument();
  });
});
