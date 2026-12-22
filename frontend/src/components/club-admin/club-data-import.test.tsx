import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import en from "@/messages/en.json";

import { ClubDataImport } from "./club-data-import";

jest.mock("@/lib/club-data-import", () => ({
  uploadImportFile: jest.fn(),
  checkImport: jest.fn(),
  listImportMappings: jest.fn(),
  deleteImportMapping: jest.fn(),
  commitImport: jest.fn(),
  downloadImportResult: jest.fn(),
  downloadImportTemplate: jest.fn(),
  readImportBatch: jest.fn(),
  saveImportMapping: jest.fn(),
  undoImport: jest.fn(),
}));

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

const api = jest.requireMock("@/lib/club-data-import") as {
  uploadImportFile: jest.Mock;
  checkImport: jest.Mock;
  commitImport: jest.Mock;
};

function addressRow(line: number, action: "create" | "update") {
  return {
    sheet: "addresses",
    line,
    status: "ok" as const,
    action,
    codes: [] as string[],
    stored_date: "",
    preview: { last_name: "EXAMPLE", first_name: "Ada" },
  };
}

function report(create: number, update: number, skip: number, error = 0) {
  const rows = [
    addressRow(2, "create"),
    addressRow(3, "create"),
    addressRow(4, "create"),
    addressRow(5, "update"),
  ];
  return {
    counts: { ok: 4 - error, warning: 0, error, create, update, skip },
    rows,
    truncated: false,
    saved: false,
    dry_run: false,
  };
}

async function openDuplicates() {
  api.uploadImportFile.mockResolvedValue({
    id: 7,
    warnings: [],
    numbers_included: false,
    sheets: [{ key: "addresses", headers: ["Street"], fields: ["line1"], suggested: {}, saved: null }],
  });
  api.checkImport.mockResolvedValueOnce(report(3, 1, 0));
  render(<ClubDataImport locale="en" />);
  const input = document.querySelector('input[type="file"]') as HTMLInputElement;
  fireEvent.change(input, { target: { files: [new File(["x"], "addresses.xlsx")] } });
  fireEvent.click(screen.getByRole("button", { name: "Upload" }));
  fireEvent.click(await screen.findByRole("button", { name: "Check the rows" }));
  expect(await screen.findByRole("button", { name: "Apply skip to all" })).toBeInTheDocument();
}

describe("ClubDataImport errors", () => {
  it("shows the skipped sheet names instead of the generic failure", async () => {
    const { ImportApiError } = await import("@/lib/import-failure");
    api.uploadImportFile.mockRejectedValue(new ImportApiError("empty_file", ["Example Club", "Other Club"]));
    render(<ClubDataImport locale="en" />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(["x"], "clubs.xlsx")] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(await screen.findByText(/These sheets were skipped: Example Club, Other Club/)).toBeInTheDocument();
    expect(screen.getByText(/members, licences, grades, emails, phones, addresses/)).toBeInTheDocument();
    expect(screen.queryByText("The file could not be checked.")).not.toBeInTheDocument();
  });

  it("keeps the generic line when the server sends an unknown reason", async () => {
    const { ImportApiError } = await import("@/lib/import-failure");
    api.uploadImportFile.mockRejectedValue(new ImportApiError("not_a_known_code"));
    render(<ClubDataImport locale="en" />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(["x"], "clubs.xlsx")] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    await waitFor(() => {
      expect(screen.getByText("The file could not be checked.")).toBeInTheDocument();
    });
  });

  it("does not skip a new address when Apply skip to all is used", async () => {
    await openDuplicates();
    fireEvent.click(screen.getByRole("button", { name: "Apply skip to all" }));
    expect(screen.getByRole("button", { name: "Import 4 rows" })).toBeInTheDocument();
  });

  it("keeps Import off when every row is skipped", async () => {
    api.uploadImportFile.mockResolvedValue({
      id: 7,
      warnings: [],
      numbers_included: false,
      sheets: [{ key: "addresses", headers: ["Street"], fields: ["line1"], suggested: {}, saved: null }],
    });
    api.checkImport.mockResolvedValueOnce({ ...report(0, 0, 4), dry_run: false });
    render(<ClubDataImport locale="en" />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(["x"], "addresses.xlsx")] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    fireEvent.click(await screen.findByRole("button", { name: "Check the rows" }));
    expect(await screen.findByText("0 to add, 0 to update, 4 to skip, 0 errors, 0 to remove")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Import" })).toBeDisabled();
  });

  it("asks for one member reference mapping on a grades sheet", async () => {
    api.uploadImportFile.mockResolvedValue({
      id: 8,
      warnings: [],
      numbers_included: false,
      sheets: [
        {
          key: "grades",
          headers: ["Member reference", "To grade", "Promotion date"],
          fields: ["member_ref", "from_grade", "to_grade", "promotion_date", "ltf_licenseid", "wt_licenseid"],
          required: ["member_ref", "to_grade", "promotion_date"],
          suggested: { "To grade": "to_grade", "Promotion date": "promotion_date" },
          saved: null,
        },
      ],
    });
    render(<ClubDataImport locale="en" />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(["x"], "grades.csv")] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    expect(await screen.findByText("Map the member column to Member reference, LTF license ID, or WT license ID.")).toBeInTheDocument();
  });

  it("marks every step complete and shows the success banner after import", async () => {
    api.uploadImportFile.mockResolvedValue({
      id: 7,
      warnings: [],
      numbers_included: false,
      sheets: [{ key: "addresses", headers: ["Street"], fields: ["street"], suggested: { Street: "street" }, saved: null }],
    });
    api.checkImport.mockResolvedValueOnce(report(1, 0, 0));
    api.commitImport.mockResolvedValue({
      id: 9,
      status: "succeeded",
      rows_done: 1,
      rows_total: 1,
      counts: { created: 1, updated: 0, skipped: 0, errors: 0 },
      late_errors: [],
      grades_included: false,
      grades_not_undone: false,
      undone: false,
      undo_open: false,
    });
    render(<ClubDataImport locale="en" />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(["x"], "addresses.xlsx")] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    fireEvent.click(await screen.findByRole("button", { name: "Check the rows" }));
    fireEvent.click(await screen.findByRole("button", { name: "Import 1 rows" }));
    expect(await screen.findByText("Import finished")).toBeInTheDocument();
    expect(screen.getByText("1 created, 0 updated, 0 skipped, 0 errors")).toBeInTheDocument();
    const lastStep = screen.getAllByText("Progress and summary")[0].closest("span.badge-success");
    expect(lastStep).not.toBeNull();
    expect(lastStep?.className).not.toContain("bg-primary");
  });

  it("keeps Import off while errors remain and skip is off", async () => {
    api.uploadImportFile.mockResolvedValue({
      id: 7,
      warnings: [],
      numbers_included: false,
      sheets: [{ key: "addresses", headers: ["Street"], fields: ["line1"], suggested: {}, saved: null }],
    });
    api.checkImport.mockResolvedValueOnce({ ...report(0, 0, 0, 2), dry_run: false });
    render(<ClubDataImport locale="en" />);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [new File(["x"], "addresses.xlsx")] } });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));
    fireEvent.click(await screen.findByRole("button", { name: "Check the rows" }));
    expect(await screen.findByRole("button", { name: "Import" })).toBeDisabled();
    expect(screen.getByText("Skip 2 rows with errors")).toBeInTheDocument();
  });
});
