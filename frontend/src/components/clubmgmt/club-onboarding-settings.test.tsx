import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { ClubOnboardingSettings } from "./club-onboarding-settings";

const getClubOnboarding = jest.fn();
const saveClubOnboarding = jest.fn();
const addClubRulesVersion = jest.fn();

jest.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  getClubOnboarding: (...args: unknown[]) => getClubOnboarding(...args),
  saveClubOnboarding: (...args: unknown[]) => saveClubOnboarding(...args),
  addClubRulesVersion: (...args: unknown[]) => addClubRulesVersion(...args),
  openClubRulesFile: jest.fn(),
  rotateJoinLink: jest.fn(),
  getJoinQr: jest.fn(),
  createJoinInvite: jest.fn(),
}));

const loaded = {
  public_link_enabled: false,
  invites_enabled: false,
  equipment_note: "",
  photo_requirement: "optional",
  medico_requirement: "optional",
  rules: [
    {
      id: 2,
      version: 2,
      effective_on: "2026-12-01",
      kind: "url",
      filename: "",
      url: "https://example.test/rules",
      sha256: "abc",
      is_current: true,
    },
  ],
  join_url: "https://example.test/join/example",
};

describe("ClubOnboardingSettings", () => {
  beforeEach(() => {
    getClubOnboarding.mockReset();
    saveClubOnboarding.mockReset();
    addClubRulesVersion.mockReset();
    getClubOnboarding.mockResolvedValue(loaded);
  });

  it("does not show the stored rules or a way to add a version", async () => {
    render(<ClubOnboardingSettings clubId={4} onError={jest.fn()} onSuccess={jest.fn()} />);
    expect(await screen.findByRole("button", { name: "onboardingSave" })).toBeInTheDocument();
    expect(screen.queryByText(/onboardingRulesVersion/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/onboardingRulesDate/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("onboardingRulesFile")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("onboardingRulesLink")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "onboardingRulesAdd" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("onboardingMedico")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "https://example.test/rules" })).not.toBeInTheDocument();
    expect(screen.getByText("onboardingFeeNote")).toBeInTheDocument();
    expect(screen.queryByText("300.00")).not.toBeInTheDocument();
  });

  it("saves the join flags and the equipment note without publishing rules", async () => {
    saveClubOnboarding.mockResolvedValue({ ...loaded, public_link_enabled: true, equipment_note: "White dobok" });
    const onSuccess = jest.fn();
    render(<ClubOnboardingSettings clubId={4} onError={jest.fn()} onSuccess={onSuccess} />);
    fireEvent.click(await screen.findByRole("checkbox", { name: "onboardingPublicLink" }));
    fireEvent.change(screen.getByLabelText("onboardingEquipment"), { target: { value: "White dobok" } });
    fireEvent.click(screen.getByRole("button", { name: "onboardingSave" }));
    await waitFor(() => expect(saveClubOnboarding).toHaveBeenCalledWith(4, expect.objectContaining({
      public_link_enabled: true,
      equipment_note: "White dobok",
      medico_requirement: "optional",
    }), "en"));
    expect(addClubRulesVersion).not.toHaveBeenCalled();
    expect(onSuccess).toHaveBeenCalledWith("onboardingSettingsSaved");
  });

  it("turns club rules on from the onboarding settings", async () => {
    saveClubOnboarding.mockResolvedValue({ ...loaded, club_rules_enabled: true });
    render(<ClubOnboardingSettings clubId={4} onError={jest.fn()} onSuccess={jest.fn()} />);
    const toggle = await screen.findByRole("switch", { name: "onboardingClubRules" });
    expect(toggle).toHaveAttribute("aria-checked", "false");
    expect(screen.getByText("onboardingClubRulesHint")).toBeInTheDocument();
    fireEvent.click(toggle);
    fireEvent.click(screen.getByRole("button", { name: "onboardingSave" }));
    await waitFor(() =>
      expect(saveClubOnboarding).toHaveBeenCalledWith(
        4,
        expect.objectContaining({ club_rules_enabled: true }),
        "en",
      ),
    );
  });
});
