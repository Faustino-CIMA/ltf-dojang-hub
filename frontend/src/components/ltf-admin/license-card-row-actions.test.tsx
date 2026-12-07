import { fireEvent, render, screen } from "@testing-library/react";

import { LicenseCardRowActions } from "@/components/ltf-admin/license-card-row-actions";

const labels = {
  menu: "Row actions",
  openDesigner: "Open designer",
  setDefault: "Set default",
  alreadyDefault: "Default",
  rename: "Rename template",
  clone: "Duplicate template",
  export: "Export",
  exporting: "Exporting",
  delete: "Delete template",
};

describe("LicenseCardRowActions", () => {
  it("puts every template action in the row menu and styles delete as destructive", () => {
    const onOpenDesigner = jest.fn();
    const onDelete = jest.fn();
    const onRename = jest.fn();
    render(
      <LicenseCardRowActions
        isDefault={false}
        busy={false}
        labels={labels}
        onOpenDesigner={onOpenDesigner}
        onSetDefault={jest.fn()}
        onRename={onRename}
        onClone={jest.fn()}
        onExport={jest.fn()}
        onDelete={onDelete}
      />
    );

    expect(screen.getAllByRole("button")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Row actions" }));
    const items = screen.getAllByRole("menuitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Open designer",
      "Set default",
      "Rename template",
      "Duplicate template",
      "Export",
      "Delete template",
    ]);
    for (const item of items) {
      expect(item.querySelector("svg")).not.toBeNull();
    }
    expect(screen.getByRole("menuitem", { name: "Delete template" })).toHaveClass("text-destructive");

    fireEvent.click(screen.getByRole("menuitem", { name: "Open designer" }));
    expect(onOpenDesigner).toHaveBeenCalledTimes(1);
    expect(onDelete).not.toHaveBeenCalled();
    expect(onRename).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Row actions" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Rename template" }));
    expect(onRename).toHaveBeenCalledTimes(1);
  });

  it("disables set default when the template is already the default", () => {
    const onSetDefault = jest.fn();
    render(
      <LicenseCardRowActions
        isDefault
        busy={false}
        labels={labels}
        onOpenDesigner={jest.fn()}
        onSetDefault={onSetDefault}
        onRename={jest.fn()}
        onClone={jest.fn()}
        onExport={jest.fn()}
        onDelete={jest.fn()}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Row actions" }));
    const setDefault = screen.getByRole("menuitem", { name: "Default" });
    expect(setDefault).toBeDisabled();
    fireEvent.click(setDefault);
    expect(onSetDefault).not.toHaveBeenCalled();
  });
});
