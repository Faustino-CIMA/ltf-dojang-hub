import { render, screen } from "@testing-library/react";

import { DocumentCategoryBadges } from "./document-category-badges";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) =>
    ({
      documentCategoryLicense: "License",
      documentCategoryModule: "Module",
      documentCategoryClubFee: "Club fee",
      documentCategoryMembership: "Membership fee",
      documentCategoryLicenseFee: "License fee",
    })[key] || key,
}));

describe("DocumentCategoryBadges", () => {
  it("shows each category and skips an empty list", () => {
    const { rerender } = render(
      <DocumentCategoryBadges categories={["license", "module", "membership_fee"]} />,
    );
    expect(screen.getByText("License")).toBeInTheDocument();
    expect(screen.getByText("Module")).toBeInTheDocument();
    expect(screen.getByText("Membership fee")).toBeInTheDocument();
    rerender(<DocumentCategoryBadges categories={[]} />);
    expect(screen.queryByText("License")).not.toBeInTheDocument();
  });
});
