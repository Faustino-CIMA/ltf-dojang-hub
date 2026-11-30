import { fireEvent, render, screen } from "@testing-library/react";

import { ClubJoinOverview } from "./club-join-overview";

const getJoinOverview = jest.fn();
const requestJoinCode = jest.fn();
const confirmJoinCode = jest.fn();

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  usePathname: () => "/en/join/example",
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  getJoinOverview: (...args: unknown[]) => getJoinOverview(...args),
  requestJoinCode: (...args: unknown[]) => requestJoinCode(...args),
  confirmJoinCode: (...args: unknown[]) => confirmJoinCode(...args),
  confirmJoinInvite: jest.fn(),
  submitAdultJoin: jest.fn(),
  lookupLuAddress: jest.fn().mockResolvedValue({ postal_code: "", localities: [], streets: [], houses: [] }),
}));

const overview = {
  name: "Example Dojang",
  city: "Exampleville",
  logo_url: "",
  email: "club@example.test",
  website: "",
  iban: "",
  bank_name: "",
  equipment_note: "",
  fees: [],
  license_fee: null,
  timetable: [],
  rules: { version: 2, effective_on: "2026-12-01", kind: "url", url: "https://example.test/rules", filename: "" },
  committee: [],
  coaches: [],
  access: "link",
  bound_email: "",
  photo_requirement: "hidden",
  medico_requirement: "hidden",
};

describe("adult join form", () => {
  beforeEach(() => {
    getJoinOverview.mockReset();
    requestJoinCode.mockReset();
    confirmJoinCode.mockReset();
    getJoinOverview.mockResolvedValue(overview);
    requestJoinCode.mockResolvedValue({ detail: "code_sent" });
    confirmJoinCode.mockResolvedValue({ detail: "code_ok", proof: "proof-1" });
  });

  it("keeps the step order, the name order, an unticked health notice, and nothing in local storage", async () => {
    const setItem = jest.spyOn(Storage.prototype, "setItem");
    render(<ClubJoinOverview token="join-token" />);
    expect(await screen.findByRole("heading", { name: "Example Dojang" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("emailLabel"), { target: { value: "lea.keller@example.test" } });
    fireEvent.click(screen.getByRole("button", { name: "emailSend" }));
    fireEvent.change(await screen.findByLabelText("emailCode"), { target: { value: "482913" } });
    fireEvent.click(screen.getByRole("button", { name: "emailCheck" }));

    const club = await screen.findByRole("heading", { name: "Example Dojang" });
    const who = await screen.findByRole("heading", { name: "whoTitle" });
    const steps = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(steps).toEqual(["progressClub", "progressWho", "progressDetails", "progressSign"]);
    expect(club.compareDocumentPosition(who) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "adultChoice" }));
    const lastName = screen.getByLabelText("lastName");
    const firstName = screen.getByLabelText("firstName");
    const signature = screen.getByRole("heading", { name: "signatureTitle" });
    expect(who.compareDocumentPosition(lastName) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(lastName.compareDocumentPosition(firstName) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(firstName.compareDocumentPosition(signature) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole("checkbox", { name: "healthConsent" })).not.toBeChecked();
    expect(screen.queryByLabelText("lastName")).toBe(lastName);

    const writes = setItem.mock.calls.length;
    fireEvent.change(screen.getByLabelText("ssnNumber"), { target: { value: "1893120105732" } });
    fireEvent.change(screen.getByLabelText("healthSummary"), { target: { value: "Inhaler in the kit bag." } });
    expect(setItem.mock.calls.length).toBe(writes);
    expect(setItem.mock.calls.some((call) => call.some((part) => String(part).includes("1893120105732")))).toBe(false);
    setItem.mockRestore();
  });
});
