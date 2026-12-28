import { fireEvent, render, screen } from "@testing-library/react";

import en from "@/messages/en.json";

import { ClubImportPreview } from "./club-import-preview";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string>) => {
    const catalog = en.ClubAdmin as Record<string, string>;
    let text = catalog[key] ?? key;
    if (values) {
      for (const [name, value] of Object.entries(values)) {
        text = text.replace(`{${name}}`, value);
      }
    }
    return text;
  },
}));

const rows = [
  {
    sheet: "addresses",
    line: 2,
    status: "ok" as const,
    action: "create" as const,
    codes: [],
    stored_date: "",
    preview: {
      member_ref: "LTF-EX-0001",
      street: "Rue Factice",
      member_last_name: "EXAMPLE",
      member_first_name: "Ada",
      member_known: "yes",
    },
  },
  {
    sheet: "addresses",
    line: 3,
    status: "error" as const,
    action: "skip" as const,
    codes: ["unknown_member"],
    stored_date: "",
    preview: {
      member_ref: "LTF-OTHER",
      street: "Rue Factice",
      member_last_name: "",
      member_first_name: "",
      member_known: "no",
    },
  },
];

describe("club import preview", () => {
  it("shows this club's member as last name then first name, and an unknown member", () => {
    render(<ClubImportPreview rows={rows} />);
    expect(screen.getByRole("columnheader", { name: "Member" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Status" })).toBeInTheDocument();
    expect(screen.getByText("EXAMPLE Ada")).toBeInTheDocument();
    expect(screen.getByText("Unknown member")).toBeInTheDocument();
    expect(screen.queryByText("SECRET")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Error (1)" }));
    expect(screen.queryByText("EXAMPLE Ada")).not.toBeInTheDocument();
    expect(screen.getByText("Unknown member")).toBeInTheDocument();
  });

  it("shows an entered Luxembourg address beside the official correction", () => {
    const onAddressChoice = jest.fn();
    render(
      <ClubImportPreview
        rows={[
          {
            sheet: "addresses",
            line: 3,
            status: "warning",
            action: "create",
            codes: ["caclr_corrected"],
            stored_date: "",
            preview: {
              street: "Rue de l'Église",
              entered_street: "Rue de l'Eglise",
              member_last_name: "EXAMPLE",
              member_first_name: "Ada",
              member_known: "yes",
            },
          },
        ]}
        onAddressChoice={onAddressChoice}
      />,
    );
    expect(screen.getByText(/Rue de l'Eglise → Rue de l'Église/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Keep the entered address" }));
    expect(onAddressChoice).toHaveBeenCalledWith("__caclr_keep:addresses:3", "1");
  });

  it("names a date of birth that does not match the social security number", () => {
    render(
      <ClubImportPreview
        rows={[
          {
            sheet: "members",
            line: 2,
            status: "error",
            action: "create",
            codes: ["dob_mismatch"],
            stored_date: "1993-12-02",
            preview: {
              last_name: "KELLER",
              first_name: "Lea",
              date_of_birth: "1993-12-02",
              social_security_number: "•••••••••••••",
              member_last_name: "KELLER",
              member_first_name: "Lea",
              member_known: "yes",
            },
          },
        ]}
      />,
    );
    expect(
      screen.getByText("The date of birth does not match the date in the social security number. The row was not added."),
    ).toBeInTheDocument();
    expect(screen.queryByText("1893120105732")).not.toBeInTheDocument();
  });
});
