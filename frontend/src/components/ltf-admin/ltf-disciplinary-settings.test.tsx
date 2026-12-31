import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { LtfDisciplinarySettings } from "@/components/ltf-admin/ltf-disciplinary-settings";
import {
  getDisciplinarySettings,
  saveDisciplinarySettings,
  uploadDisciplinaryRegulation,
} from "@/lib/disciplinary-api";

jest.mock("next-intl", () => {
  const translate = (key: string) => key;
  return {
    useTranslations: () => translate,
    useLocale: () => "en",
  };
});

jest.mock("@/lib/disciplinary-api", () => ({
  getDisciplinarySettings: jest.fn(),
  saveDisciplinarySettings: jest.fn(),
  uploadDisciplinaryRegulation: jest.fn(),
  markDisciplinaryRegulationCurrent: jest.fn(),
}));

const load = getDisciplinarySettings as jest.MockedFunction<typeof getDisciplinarySettings>;
const save = saveDisciplinarySettings as jest.MockedFunction<typeof saveDisciplinarySettings>;
const upload = uploadDisciplinaryRegulation as jest.MockedFunction<typeof uploadDisciplinaryRegulation>;

const settings = {
  defense_days: 14,
  revocation_ban_days: 90,
  appeal_days: 14,
  current_regulation_id: null,
  regulations: [],
};

describe("LTF disciplinary settings", () => {
  beforeEach(() => {
    load.mockResolvedValue(settings);
    save.mockResolvedValue({ ...settings, defense_days: 21 });
    upload.mockResolvedValue({
      id: 1,
      version: 1,
      effective_on: "2026-01-01",
      filename: "rules.pdf",
      sha256: "abc",
      is_current: true,
      created_at: "",
    });
  });

  it("shows the default defense days and a styled file picker", async () => {
    render(<LtfDisciplinarySettings onError={jest.fn()} onSaved={jest.fn()} />);
    expect(await screen.findByLabelText(/disciplinaryDefenseDaysLabel/)).toHaveValue(14);
    expect(screen.getByRole("button", { name: "disciplinaryChooseFile" })).toBeInTheDocument();
    expect(document.querySelector('input[type="file"]')).toHaveClass("sr-only");
  });

  it("replaces and removes a chosen regulation file", async () => {
    render(<LtfDisciplinarySettings onError={jest.fn()} onSaved={jest.fn()} />);
    await screen.findByLabelText(/disciplinaryDefenseDaysLabel/);
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["%PDF-1.4"], "rules.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [file] } });
    expect(await screen.findByRole("button", { name: "disciplinaryReplaceFile" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "disciplinaryRemoveFile" }));
    expect(screen.getByRole("button", { name: "disciplinaryChooseFile" })).toBeInTheDocument();
  });

  it("saves the defense days", async () => {
    const onSaved = jest.fn();
    render(<LtfDisciplinarySettings onError={jest.fn()} onSaved={onSaved} />);
    fireEvent.change(await screen.findByLabelText(/disciplinaryDefenseDaysLabel/), {
      target: { value: "21" },
    });
    fireEvent.click(screen.getByRole("button", { name: "disciplinarySaveSettings" }));
    await waitFor(() => expect(save).toHaveBeenCalled());
    expect(save.mock.calls[0][0].defense_days).toBe(21);
    expect(onSaved).toHaveBeenCalledWith("disciplinarySettingsSaved");
  });
});
