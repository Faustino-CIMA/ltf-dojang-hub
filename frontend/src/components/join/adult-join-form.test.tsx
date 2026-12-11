import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import { ImportSuccessConfetti } from "@/components/import/import-success-confetti";

import { ClubJoinOverview } from "./club-join-overview";
import { clearJoinDraft } from "./join-draft";

const getJoinOverview = jest.fn();
const requestJoinCode = jest.fn();
const confirmJoinCode = jest.fn();
const lookupJoinAddress = jest.fn();
const submitAdultJoin = jest.fn();
const confetti = Object.assign(jest.fn(), { reset: jest.fn() });

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  usePathname: () => "/en/join/example",
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock("canvas-confetti", () => ({
  __esModule: true,
  default: confetti,
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  JOIN_RESUME_PROOF: "cookie",
  getJoinOverview: (...args: unknown[]) => getJoinOverview(...args),
  requestJoinCode: (...args: unknown[]) => requestJoinCode(...args),
  confirmJoinCode: (...args: unknown[]) => confirmJoinCode(...args),
  confirmJoinInvite: jest.fn(),
  submitAdultJoin: (...args: unknown[]) => submitAdultJoin(...args),
  lookupLuAddress: jest.fn().mockResolvedValue({ postal_code: "", localities: [], streets: [], houses: [] }),
  lookupJoinAddress: (...args: unknown[]) => lookupJoinAddress(...args),
}));

function setMotion(reduced: boolean) {
  window.matchMedia = ((query: string) => ({
    matches: reduced && query.includes("reduce"),
    media: query,
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
    addListener: jest.fn(),
    removeListener: jest.fn(),
    dispatchEvent: jest.fn(),
    onchange: null,
  })) as unknown as typeof window.matchMedia;
}

async function openAdultForm() {
  clearJoinDraft("join-token");
  render(<ClubJoinOverview token="join-token" />);
  expect(await screen.findByRole("heading", { name: "Example Dojang" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("emailLabel"), { target: { value: "lea.keller@example.test" } });
  fireEvent.click(screen.getByRole("button", { name: "emailSend" }));
  fireEvent.change(await screen.findByLabelText("emailCode"), { target: { value: "482913" } });
  fireEvent.click(screen.getByRole("button", { name: "emailCheck" }));
  await screen.findByRole("heading", { name: "whoTitle" });
  fireEvent.click(screen.getByRole("button", { name: "adultChoice" }));
  fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
  expect(await screen.findByLabelText("lastName")).toBeInTheDocument();
}

function fillAbout() {
  fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
  fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
  fireEvent.change(screen.getByLabelText("birthDate"), { target: { value: "1971-10-02" } });
  fireEvent.change(screen.getByLabelText("sex"), { target: { value: "F" } });
  fireEvent.change(screen.getByLabelText("nationality"), { target: { value: "LU" } });
  fireEvent.change(screen.getByLabelText("ssnNumber"), { target: { value: "1971100213046" } });
  fireEvent.change(screen.getByLabelText("phoneMobile"), { target: { value: "621000000" } });
}

function fillAddress() {
  fireEvent.change(screen.getByLabelText("postalCode"), { target: { value: "1234" } });
  fireEvent.change(screen.getByLabelText("locality"), { target: { value: "Exampleville" } });
  fireEvent.change(screen.getByLabelText("street"), { target: { value: "Rue des Exemples" } });
  fireEvent.change(screen.getByLabelText("houseNumber"), { target: { value: "12" } });
}

function drawSignature() {
  const canvas = document.querySelector("canvas");
  if (!canvas) throw new Error("signature pad missing");
  fireEvent.pointerDown(canvas, { clientX: 8, clientY: 8, pointerId: 1 });
  fireEvent.pointerMove(canvas, { clientX: 24, clientY: 16, pointerId: 1 });
  fireEvent.pointerUp(canvas, { clientX: 24, clientY: 16, pointerId: 1 });
}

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
  health_questions: [
    { code: "asthma", allows_note: false, label_en: "Asthma", label_fr: "Asthme", label_de: "Asthma", label_lb: "Asthma" },
    { code: "other", allows_note: true, label_en: "Other", label_fr: "Autre", label_de: "Andere", label_lb: "Aner" },
  ],
};

describe("adult join form", () => {
  beforeEach(() => {
    getJoinOverview.mockReset();
    requestJoinCode.mockReset();
    confirmJoinCode.mockReset();
    submitAdultJoin.mockReset();
    confetti.mockReset();
    getJoinOverview.mockResolvedValue(overview);
    requestJoinCode.mockResolvedValue({ detail: "code_sent" });
    confirmJoinCode.mockResolvedValue({ detail: "code_ok", proof: "proof-1" });
    submitAdultJoin.mockResolvedValue({ detail: "stored" });
    lookupJoinAddress.mockReset();
    lookupJoinAddress.mockResolvedValue({ postal_code: "1234", localities: ["Exampleville"], streets: ["Rue des Exemples"], houses: [] });
    setMotion(false);
    HTMLCanvasElement.prototype.getContext = jest.fn(() => null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
  });

  it("opens a wizard and blocks Next until the step is valid", async () => {
    await openAdultForm();
    expect(screen.queryByRole("heading", { name: "whoTitle" })).not.toBeInTheDocument();
    const labels = ["wizardAbout", "wizardAddress", "wizardRules", "wizardReview"];
    const pills = labels.map((label) => screen.getAllByText(label)[0]);
    for (let index = 0; index < pills.length - 1; index += 1) {
      expect(pills[index].compareDocumentPosition(pills[index + 1]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    const lastName = screen.getByLabelText("lastName");
    const firstName = screen.getByLabelText("firstName");
    expect(lastName.compareDocumentPosition(firstName) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("name_required")).toBeInTheDocument();
    expect(screen.getByLabelText("lastName")).toBeInTheDocument();

    const listeners = jest.spyOn(window, "addEventListener");
    fillAbout();
    await waitFor(() => expect(listeners.mock.calls.some((call) => call[0] === "beforeunload")).toBe(true));
    listeners.mockRestore();
    expect(screen.getAllByText("02.10.1971")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByLabelText("postalCode")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("address_required")).toBeInTheDocument();
    expect(screen.getByLabelText("postalCode")).toBeInTheDocument();
  });

  it("shows a bad number, a date mismatch, and a blank number on the About step", async () => {
    await openAdultForm();
    fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
    fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
    fireEvent.change(screen.getByLabelText("birthDate"), { target: { value: "1971-10-02" } });
    fireEvent.change(screen.getByLabelText("sex"), { target: { value: "F" } });
    fireEvent.change(screen.getByLabelText("nationality"), { target: { value: "LU" } });
    fireEvent.change(screen.getByLabelText("phoneMobile"), { target: { value: "621000000" } });
    const number = screen.getByLabelText("ssnNumber");
    expect(number).toHaveAttribute("inputMode", "numeric");

    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("ssn_invalid")).toBeInTheDocument();
    expect(screen.getByLabelText("lastName")).toBeInTheDocument();

    fireEvent.change(number, { target: { value: "1971100213047" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("ssn_invalid")).toBeInTheDocument();

    fireEvent.change(number, { target: { value: "1971100213046" } });
    fireEvent.change(screen.getByLabelText("birthDate"), { target: { value: "1971-10-03" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("ssn_invalid")).toBeInTheDocument();
    expect(screen.queryByLabelText("postalCode")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("ssnCountry"), { target: { value: "DE" } });
    fireEvent.change(number, { target: { value: "A123456789" } });
    expect(number).not.toHaveAttribute("inputMode", "numeric");
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("ssn_invalid")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("ssnCountry"), { target: { value: "FR" } });
    expect(number).not.toHaveAttribute("inputMode", "numeric");
  });

  it("marks the last name, shows the legend, and leaves the home phone unmarked", async () => {
    await openAdultForm();
    expect(screen.getByText("requiredLegend")).toBeInTheDocument();
    expect(screen.getByText("phoneEither")).toBeInTheDocument();
    expect(screen.getByLabelText("lastName").parentElement).toHaveTextContent("*");
    expect(screen.getByLabelText("phoneHome").parentElement).not.toHaveTextContent("*");
    expect(screen.queryByText("Every field on this form is required.")).not.toBeInTheDocument();
    expect(screen.queryByText("Tous les champs de ce formulaire sont obligatoires.")).not.toBeInTheDocument();
    expect(screen.queryByText("Alle Felder in diesem Formular sind Pflichtfelder.")).not.toBeInTheDocument();
    expect(screen.queryByText("All Felder an dësem Formulaire sinn obligatoresch.")).not.toBeInTheDocument();
  });

  it("returns to the choice buttons from the first step", async () => {
    await openAdultForm();
    fireEvent.click(screen.getByRole("button", { name: "paginationPrevious" }));
    fireEvent.click(screen.getByRole("button", { name: "wizardLeave" }));
    expect(await screen.findByRole("heading", { name: "whoTitle" })).toBeInTheDocument();
    expect(screen.queryByLabelText("lastName")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "childChoice" }));
    fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
    expect(screen.getByRole("heading", { name: "guardianTitle" })).toBeInTheDocument();
    expect(screen.queryByText("childLater")).not.toBeInTheDocument();
  });

  it("keeps one child, adds another, and refuses an adult date on the child path", async () => {
    const setItem = jest.spyOn(Storage.prototype, "setItem");
    clearJoinDraft("join-token");
    render(<ClubJoinOverview token="join-token" />);
    expect(await screen.findByRole("heading", { name: "Example Dojang" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("emailLabel"), { target: { value: "ada.guardian@example.test" } });
    fireEvent.click(screen.getByRole("button", { name: "emailSend" }));
    fireEvent.change(await screen.findByLabelText("emailCode"), { target: { value: "482913" } });
    fireEvent.click(screen.getByRole("button", { name: "emailCheck" }));
    await screen.findByRole("heading", { name: "whoTitle" });
    const writes = setItem.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "childChoice" }));
    fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
    expect(screen.getByRole("checkbox", { name: "alsoJoining" })).not.toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: "alsoJoining" }));
    expect(screen.getByLabelText("birthDate")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "alsoJoining" }));
    fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
    fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
    fireEvent.change(screen.getByLabelText("guardianMobile"), { target: { value: "621000000" } });
    fireEvent.change(screen.getByLabelText("childRelation"), { target: { value: "mother" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByRole("heading", { name: "childHeading 1" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "removeChild" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "addChild" }));
    expect(screen.getByRole("heading", { name: "childHeading 2" })).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: "removeChild" })[0]);
    expect(screen.queryByRole("heading", { name: "childHeading 2" })).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
    fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Ada" } });
    const birth = screen.getByLabelText("birthDate");
    fireEvent.change(birth, { target: { value: "1971-10-02" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("age_adult")).toBeInTheDocument();
    expect(setItem.mock.calls.length).toBe(writes);
  });

  it("does not ask health questions and stores nothing in the browser", async () => {
    const setItem = jest.spyOn(Storage.prototype, "setItem");
    await openAdultForm();
    const writes = setItem.mock.calls.length;
    fillAbout();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    fillAddress();
    expect(lookupJoinAddress).toHaveBeenCalledWith("join-token", "1234", "");
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByRole("heading", { name: "wizardRules" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "wizardHealth" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("medicoFile")).not.toBeInTheDocument();
    expect(screen.queryByText("Apte")).not.toBeInTheDocument();
    expect(setItem.mock.calls.length).toBe(writes);
    expect(setItem.mock.calls.some((call) => call.some((part) => String(part).includes("1971100213046")))).toBe(false);
    setItem.mockRestore();
  });

  it("hides the social security number on review and welcomes the person", async () => {
    const previousContext = HTMLCanvasElement.prototype.getContext;
    const previousBlob = HTMLCanvasElement.prototype.toBlob;
    const previousCapture = HTMLCanvasElement.prototype.setPointerCapture;
    const previousRect = HTMLCanvasElement.prototype.getBoundingClientRect;
    const ctx = {
      setTransform: jest.fn(),
      beginPath: jest.fn(),
      moveTo: jest.fn(),
      lineTo: jest.fn(),
      stroke: jest.fn(),
    };
    HTMLCanvasElement.prototype.getContext = jest.fn(() => ctx) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.toBlob = ((callback: BlobCallback) => {
      callback(new Blob(["png"], { type: "image/png" }));
    }) as HTMLCanvasElement["toBlob"];
    HTMLCanvasElement.prototype.setPointerCapture = jest.fn();
    HTMLCanvasElement.prototype.getBoundingClientRect = () =>
      ({ width: 480, height: 240, left: 0, top: 0, right: 480, bottom: 240, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;
    try {
    await openAdultForm();
    fillAbout();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    fillAddress();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.queryByLabelText("photoFile")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "wizardRules" })).toBeInTheDocument();
    expect(screen.getByText("publicationSummary")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "publicationSelectAll" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "publicationClear" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "publicationLawLink" })).not.toBeInTheDocument();
    for (const name of ["publishSocial", "publishWebpage", "publishPrint"]) {
      const group = screen.getByRole("group", { name });
      expect(within(group).getByRole("radio", { name: "publicationAgree" })).not.toBeChecked();
      expect(within(group).getByRole("radio", { name: "publicationDecline" })).not.toBeChecked();
    }
    fireEvent.click(screen.getByRole("button", { name: "publicationMore" }));
    expect(screen.getByRole("link", { name: "publicationLawLink" })).toHaveAttribute(
      "href",
      "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679",
    );
    expect(screen.queryByRole("checkbox", { name: "publishFacebook" })).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: /rulesAccept/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "signerName" })).not.toBeInTheDocument();
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("publication_required")).toBeInTheDocument();
    for (const name of ["publishSocial", "publishWebpage", "publishPrint"]) {
      fireEvent.click(within(screen.getByRole("group", { name })).getByRole("radio", { name: "publicationDecline" }));
    }
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("signature_missing")).toBeInTheDocument();
    drawSignature();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("•".repeat(13))).toBeInTheDocument();
    expect(screen.queryByText("1971100213046")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "submitApplication" }));
    await waitFor(() => expect(submitAdultJoin).toHaveBeenCalled());
    const sent = submitAdultJoin.mock.calls[0][1] as FormData;
    expect(sent.has("photo")).toBe(false);
    expect(sent.get("signer_name")).toBeNull();
    expect(sent.get("rules_accepted")).toBeNull();
    expect(JSON.parse(String(sent.get("publication")))).toEqual({
      publish_social: false,
      publish_webpage: false,
      publish_print: false,
    });
    expect(await screen.findByRole("heading", { name: "wizardWelcome Example Dojang" })).toBeInTheDocument();
    expect(screen.getByText("wizardWelcomeBody")).toBeInTheDocument();
    await waitFor(() => expect(confetti).toHaveBeenCalled());
    } finally {
      HTMLCanvasElement.prototype.getContext = previousContext;
      HTMLCanvasElement.prototype.toBlob = previousBlob;
      HTMLCanvasElement.prototype.setPointerCapture = previousCapture;
      HTMLCanvasElement.prototype.getBoundingClientRect = previousRect;
    }
  });

  it("skips confetti when reduced motion is on", async () => {
    setMotion(true);
    render(<ImportSuccessConfetti active />);
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(confetti).not.toHaveBeenCalled();
  });
});
