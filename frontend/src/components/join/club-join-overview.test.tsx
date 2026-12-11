import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { ClubJoinOverview } from "./club-join-overview";
import { clearJoinDraft } from "./join-draft";

const mockLocale = { current: "en" };
const mockPush = jest.fn();

const getJoinOverview = jest.fn();
const requestJoinCode = jest.fn();
const confirmJoinCode = jest.fn();

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => mockLocale.current,
}));

jest.mock("next/navigation", () => ({
  usePathname: () => `/${mockLocale.current}/join/4`,
  useRouter: () => ({ push: mockPush }),
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  JOIN_RESUME_PROOF: "cookie",
  getJoinOverview: (...args: unknown[]) => getJoinOverview(...args),
  requestJoinCode: (...args: unknown[]) => requestJoinCode(...args),
  confirmJoinCode: (...args: unknown[]) => confirmJoinCode(...args),
  confirmJoinInvite: jest.fn(),
}));

const overview = {
  name: "Example Dojang",
  city: "Exampleville",
  logo_url: "",
  email: "club@example.test",
  website: "https://example.test",
  iban: "LU00EXAMPLE",
  bank_name: "",
  equipment_note: "Bring a white dobok.",
  fees: [{ name: "Adult", amount: "180.00", billings: 1, invoices: ["180.00"] }],
  license_fee: { name: "License fee", amount: "25.00" },
  timetable: [
    {
      name: "Kids class",
      audience: "kids",
      weekday: 0,
      start_time: "18:00",
      end_time: "19:00",
      place: "Example Hall",
    },
  ],
  rules: {
    version: 2,
    effective_on: "2026-12-01",
    kind: "url",
    url: "https://example.test/rules",
    filename: "",
  },
  committee: [{ role: "president", title: "", name: "KELLER Lea" }],
  coaches: ["Silva Noa"],
  access: "link",
  bound_email: "",
};

describe("ClubJoinOverview", () => {
  beforeEach(() => {
    mockLocale.current = "en";
    mockPush.mockReset();
    getJoinOverview.mockReset();
    requestJoinCode.mockReset();
    confirmJoinCode.mockReset();
    getJoinOverview.mockResolvedValue(overview);
    requestJoinCode.mockResolvedValue({ detail: "code_sent" });
    confirmJoinCode.mockResolvedValue({ detail: "code_ok", proof: "proof-1" });
  });

  it("shows the public club facts and not a member list", async () => {
    render(<ClubJoinOverview token="join-token" />);
    expect(await screen.findByRole("heading", { name: "Example Dojang" })).toBeInTheDocument();
    expect(screen.getByText("Exampleville")).toBeInTheDocument();
    expect(screen.getByText("feeYearly Adult 180.00")).toBeInTheDocument();
    expect(screen.getByText("licenseFee · 25.00 EUR")).toBeInTheDocument();
    expect(screen.getByText("weekday0 · 18:00–19:00")).toBeInTheDocument();
    expect(screen.getByText("Kids class · audience_kids · Example Hall")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "rulesLink" })).not.toBeInTheDocument();
    expect(screen.queryByText("01.12.2026")).not.toBeInTheDocument();
    expect(screen.getByText("Bring a white dobok.")).toBeInTheDocument();
    expect(screen.getByText("club@example.test")).toBeInTheDocument();
    expect(screen.getByText("LU00EXAMPLE")).toBeInTheDocument();
    expect(screen.getByText("role_president · KELLER Lea")).toBeInTheDocument();
    expect(screen.getByText("Silva Noa")).toBeInTheDocument();
    expect(screen.queryByText(/HIDDENPERSON/)).not.toBeInTheDocument();
  });

  it("shows a successful send as a normal note, not an error", async () => {
    render(<ClubJoinOverview token="join-token" />);
    fireEvent.change(await screen.findByLabelText("emailLabel"), { target: { value: "lea.keller@example.test" } });
    fireEvent.click(screen.getByRole("button", { name: "emailSend" }));
    const note = await screen.findByText("emailSent");
    expect(note).toHaveClass("text-foreground");
    expect(note).not.toHaveClass("text-destructive");
  });

  it("returns to who is joining when the same device already proved the email", async () => {
    getJoinOverview.mockResolvedValue({ ...overview, resumed: true, bound_email: "lea.keller@example.test" });
    render(<ClubJoinOverview token="join-token" />);
    expect(await screen.findByRole("heading", { name: "whoTitle" })).toBeInTheDocument();
    expect(screen.queryByLabelText("emailLabel")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("lastName")).not.toBeInTheDocument();
  });

  it("opens the adult wizard instead of leaving the form under the choice buttons", async () => {
    clearJoinDraft("join-token");
    render(<ClubJoinOverview token="join-token" />);
    fireEvent.change(await screen.findByLabelText("emailLabel"), { target: { value: "lea.keller@example.test" } });
    fireEvent.click(screen.getByRole("button", { name: "emailSend" }));
    fireEvent.change(await screen.findByLabelText("emailCode"), { target: { value: "482913" } });
    fireEvent.click(screen.getByRole("button", { name: "emailCheck" }));
    expect(await screen.findByRole("heading", { name: "whoTitle" })).toBeInTheDocument();
    expect(screen.getByText("feeYearly Adult 180.00")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "adultChoice" }));
    fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
    expect(screen.getByLabelText("lastName")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "whoTitle" })).not.toBeInTheDocument();
    expect(screen.queryByText("feeYearly Adult 180.00")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "paginationPrevious" }));
    fireEvent.click(screen.getByRole("button", { name: "wizardLeave" }));
    expect(await screen.findByRole("heading", { name: "whoTitle" })).toBeInTheDocument();
    expect(screen.getByText("feeYearly Adult 180.00")).toBeInTheDocument();
  });

  it("keeps the adult step and the typed name when the language changes", async () => {
    clearJoinDraft("join-token");
    getJoinOverview.mockResolvedValue({ ...overview, resumed: true, bound_email: "lea.keller@example.test" });
    const first = render(<ClubJoinOverview token="join-token" />);
    fireEvent.click(await screen.findByRole("button", { name: "adultChoice" }));
    fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
    fireEvent.change(await screen.findByLabelText("lastName"), { target: { value: "Keller" } });
    fireEvent.click(screen.getByRole("button", { name: "languageLabel" }));
    fireEvent.click(screen.getByRole("button", { name: "Français" }));
    await waitFor(() => expect(mockPush).toHaveBeenCalledWith("/fr/join/4"));
    first.unmount();
    mockLocale.current = "fr";
    const second = render(<ClubJoinOverview token="join-token" />);
    expect(await screen.findByLabelText("lastName")).toHaveValue("Keller");
    expect(screen.queryByRole("heading", { name: "whoTitle" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("emailLabel")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "paginationPrevious" }));
    fireEvent.click(screen.getByRole("button", { name: "wizardLeave" }));
    expect(await screen.findByRole("heading", { name: "whoTitle" })).toBeInTheDocument();
    second.unmount();
    render(<ClubJoinOverview token="join-token" />);
    expect(await screen.findByRole("heading", { name: "whoTitle" })).toBeInTheDocument();
    expect(screen.queryByLabelText("lastName")).not.toBeInTheDocument();
  });
});
