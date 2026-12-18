import { fireEvent, render, screen } from "@testing-library/react";

import { FeatureSwitches } from "./feature-switches";

jest.mock("@/components/desk-access", () => ({
  useDeskAccess: () => ({ readOnly: false, viewOnlyLabel: "" }),
}));

describe("feature switches", () => {
  it("shows the federation print switch off and reports a change", () => {
    const onToggle = jest.fn();
    render(
      <FeatureSwitches
        title="Club permissions"
        rows={[
          { id: "national_team", label: "National Team", checked: true },
          {
            id: "allow_clubs_print_license_cards",
            label: "Allow clubs to print license cards",
            hint: "LTF can always print license cards.",
            checked: false,
          },
        ]}
        onToggle={onToggle}
      />,
    );
    expect(screen.getByRole("switch", { name: "National Team" })).toBeChecked();
    const printSwitch = screen.getByRole("switch", { name: "Allow clubs to print license cards" });
    expect(printSwitch).not.toBeChecked();
    expect(screen.getByText("LTF can always print license cards.")).toBeInTheDocument();
    fireEvent.click(printSwitch);
    expect(onToggle).toHaveBeenCalledWith("allow_clubs_print_license_cards", true);
  });
});
