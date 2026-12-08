import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { MemberFormPanel } from "@/components/club-admin/member-form-panel";
import type { Member } from "@/lib/club-admin-api";

jest.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string) => key,
}));

const updateMember = jest.fn();

jest.mock("@/lib/club-admin-api", () => ({
  updateMember: (...args: unknown[]) => updateMember(...args),
  createMember: jest.fn(),
  getClubs: jest.fn(),
}));

beforeAll(() => {
  HTMLElement.prototype.hasPointerCapture = () => false;
  HTMLElement.prototype.setPointerCapture = () => undefined;
  HTMLElement.prototype.releasePointerCapture = () => undefined;
  HTMLElement.prototype.scrollIntoView = () => undefined;
  global.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});

const member = {
  id: 7,
  user: null,
  club: 3,
  first_name: "Ada Jules",
  last_name: "SILVA",
  usual_name: "",
  sex: "F",
  email: "ada.silva@example.test",
  wt_licenseid: "",
  ltf_licenseid: "LTF-1001",
  date_of_birth: "1990-01-02",
  belt_rank: "10th Kup",
  primary_license_role: "",
  secondary_license_role: "",
  social_security_number: "•••••••••••••",
  social_security_country: "LU",
  nationality_1: "LU",
  nationality_2: "PT",
  card_verified: false,
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
} as Member;

function renderEdit() {
  updateMember.mockResolvedValue(member);
  return render(
    <MemberFormPanel
      open
      mode="edit"
      member={member}
      clubs={[]}
      selectedClubId={3}
      onClose={() => undefined}
      onSaved={() => undefined}
    />,
  );
}

function nationalitySelects() {
  return Array.from(document.querySelectorAll("select"));
}

describe("MemberFormPanel nationality", () => {
  beforeEach(() => {
    updateMember.mockReset();
  });

  it("keeps stored nationalities when the save only shortens the given name", async () => {
    renderEdit();
    const firstName = screen.getByLabelText(/firstNameLabel/);
    await waitFor(() => expect(firstName).toHaveValue("Ada Jules"));
    await waitFor(() => expect(nationalitySelects().length).toBeGreaterThanOrEqual(2));

    for (const select of nationalitySelects()) {
      fireEvent.change(select, { target: { value: "" } });
    }
    fireEvent.change(firstName, { target: { value: "Ada" } });
    fireEvent.click(screen.getByRole("button", { name: "updateMember" }));

    await waitFor(() => expect(updateMember).toHaveBeenCalledTimes(1));
    expect(updateMember).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        first_name: "Ada",
        nationality_1: "LU",
        nationality_2: "PT",
      }),
    );
  });

  it("still saves a cleared nationality and a chosen country", async () => {
    renderEdit();
    await waitFor(() => {
      const selects = nationalitySelects();
      expect(selects[0]?.querySelector('option[value="none"]')).toBeTruthy();
      expect(selects[0]?.querySelector('option[value="FR"]')).toBeTruthy();
    });
    const [first, second] = nationalitySelects();
    fireEvent.change(first, { target: { value: "none" } });
    fireEvent.change(second, { target: { value: "FR" } });
    fireEvent.click(screen.getByRole("button", { name: "updateMember" }));

    await waitFor(() => expect(updateMember).toHaveBeenCalledTimes(1));
    expect(updateMember).toHaveBeenCalledWith(
      7,
      expect.objectContaining({
        nationality_1: "",
        nationality_2: "FR",
      }),
    );
  });

  it("shows a rejected social security number under the field", async () => {
    renderEdit();
    updateMember.mockRejectedValue(
      Object.assign(new Error("The social security number check digit is not valid."), {
        body: { social_security_number: ["The social security number check digit is not valid."] },
      }),
    );
    fireEvent.click(screen.getByRole("button", { name: "updateMember" }));
    const message = await screen.findByText("ssnChecksum");
    expect(message).toHaveClass("text-destructive");
    expect(screen.getByLabelText("ssn")).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByText("The social security number check digit is not valid.")).not.toBeInTheDocument();
  });
});
