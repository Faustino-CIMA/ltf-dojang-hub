import { fireEvent, render, screen } from "@testing-library/react";

import { ChildJoinForm } from "./child-join-form";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  lookupJoinAddress: jest.fn(),
  submitChildJoin: jest.fn(),
  cancelSignatureHandoff: jest.fn(() => Promise.resolve()),
}));

describe("ChildJoinForm", () => {
  it("keeps at least one child, and shows adult fields when the guardian also joins", () => {
    render(
      <ChildJoinForm
        token="join-token"
        proof="proof"
        email="ada.guardian@example.test"
        clubName="Example Dojang"
        medicoRequirement="optional"
        onLeave={() => undefined}
      />,
    );
    expect(screen.getByRole("checkbox", { name: "alsoJoining" })).not.toBeChecked();
    expect(screen.queryByLabelText("birthDate")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "alsoJoining" }));
    expect(screen.getByLabelText("birthDate")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "alsoJoining" }));
    expect(screen.queryByLabelText("birthDate")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
    fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
    fireEvent.change(screen.getByLabelText("guardianMobile"), { target: { value: "621000000" } });
    fireEvent.change(screen.getByLabelText("contactRelation"), { target: { value: "mother" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByRole("heading", { name: "childHeading 1" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "removeChild" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "addChild" }));
    expect(screen.getByRole("heading", { name: "childHeading 2" })).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: "removeChild" })[0]);
    expect(screen.queryByRole("heading", { name: "childHeading 2" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "removeChild" })).not.toBeInTheDocument();
  });
});
