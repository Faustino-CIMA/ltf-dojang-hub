import { duplicateTemplateName } from "./duplicate-template-name";

function format(name: string) {
  return (copyNumber: number) =>
    copyNumber === 1 ? `${name} (copy)` : `${name} (copy ${copyNumber})`;
}

describe("duplicateTemplateName", () => {
  it("names the first copy with the word copy", () => {
    expect(duplicateTemplateName("Example card", ["Example card"], format("Example card"))).toBe(
      "Example card (copy)",
    );
  });

  it("uses the next number when that copy already exists", () => {
    expect(
      duplicateTemplateName(
        "Example card",
        ["Example card", "Example card (copy)"],
        format("Example card"),
      ),
    ).toBe("Example card (copy 2)");
  });
});
