import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { getOpsModules, setClubModuleAssignment } from "@/lib/modules-api";

import { OpsModulesDesk } from "./ops-modules-desk";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock("@/lib/modules-api", () => ({
  getOpsModules: jest.fn(),
  mintProductCode: jest.fn(),
  redeemProductCode: jest.fn(),
  setClubModuleAssignment: jest.fn(),
}));

const load = getOpsModules as jest.Mock;
const save = setClubModuleAssignment as jest.Mock;

describe("Ops modules desk", () => {
  beforeEach(() => {
    load.mockResolvedValue({
      install_id: "install",
      can_mint_locally: false,
      modules: [
        {
          id: "competition",
          label: "Competition",
          scope: "club",
          description: "",
          shipped: true,
          entitled: true,
          status: "active",
        },
      ],
      clubs: [{ id: 2, name: "Example Club" }],
      assignments: [{ club_id: 2, module_id: "competition", enabled: true }],
      redemptions: [],
    });
    save.mockResolvedValue({});
  });

  it("asks for a reason before switching a club module off", async () => {
    render(<OpsModulesDesk />);
    const toggle = await screen.findByRole("switch", { name: "modulesOn" });
    fireEvent.click(toggle);
    expect(await screen.findByRole("heading", { name: "modulesSwitchOffTitle" })).toBeInTheDocument();
    const confirm = screen.getByRole("button", { name: "modulesSwitchOffConfirm" });
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/modulesSwitchOffReason/), { target: { value: "Closed for the season" } });
    fireEvent.click(screen.getByRole("button", { name: "modulesSwitchOffConfirm" }));
    await waitFor(() =>
      expect(save).toHaveBeenCalledWith(2, "competition", false, "Closed for the season"),
    );
  });
});
