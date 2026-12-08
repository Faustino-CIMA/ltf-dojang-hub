import { fireEvent, render, screen } from "@testing-library/react";

import { JoinFileField } from "./join-file-field";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

describe("join file field", () => {
  it("uses a button, shows the chosen name, and can remove it", () => {
    const onChange = jest.fn();
    const { rerender } = render(<JoinFileField id="join-photo" accept="image/*" file={null} onChange={onChange} />);
    const input = document.getElementById("join-photo") as HTMLInputElement;
    expect(input.className).toContain("sr-only");
    expect(screen.getByRole("button", { name: "joinChooseFile" })).toBeInTheDocument();
    expect(screen.getByText("joinNoFile")).toBeInTheDocument();
    const file = new File(["png"], "lea-keller.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });
    expect(onChange).toHaveBeenCalledWith(file);

    rerender(<JoinFileField id="join-photo" accept="image/*" file={file} onChange={onChange} />);
    expect(screen.getByText("lea-keller.png")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "joinReplaceFile" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "joinRemoveFile" }));
    expect(onChange).toHaveBeenCalledWith(null);
  });
});
