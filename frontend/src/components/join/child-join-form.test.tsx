import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import { submitChildJoin } from "@/lib/clubmgmt-api";

import de from "../../messages/de.json";
import en from "../../messages/en.json";
import fr from "../../messages/fr.json";
import lb from "../../messages/lb.json";

import { ChildJoinForm } from "./child-join-form";
import { clearJoinDraft } from "./join-draft";

jest.mock("next/navigation", () => ({
  usePathname: () => "/en/join/example",
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  lookupJoinAddress: jest.fn(),
  submitChildJoin: jest.fn(() => Promise.resolve()),
  cancelSignatureHandoff: jest.fn(() => Promise.resolve()),
  createSignatureHandoff: jest.fn(() => Promise.resolve({ token: "hand" })),
  pollSignatureHandoff: jest.fn(() => Promise.resolve({ status: "pending" })),
}));

async function chooseLanguage() {
  fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
}

describe("ChildJoinForm", () => {
  beforeAll(() => {
    window.matchMedia = ((query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false,
    })) as unknown as typeof window.matchMedia;
  });

  it("keeps at least one child, and shows adult fields when the guardian also joins", async () => {
    clearJoinDraft("join-token");
    render(
      <ChildJoinForm
        token="join-token"
        proof="proof"
        email="ada.guardian@example.test"
        clubName="Example Dojang"
        onLeave={() => undefined}
      />,
    );
    await chooseLanguage();
    expect(screen.getByRole("checkbox", { name: "alsoJoining" })).not.toBeChecked();
    expect(screen.queryByLabelText("birthDate")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "alsoJoining" }));
    expect(screen.getByLabelText("birthDate")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "alsoJoining" }));
    expect(screen.queryByLabelText("birthDate")).not.toBeInTheDocument();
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
    expect(screen.queryByRole("button", { name: "removeChild" })).not.toBeInTheDocument();
  });

  it("has no rules checkbox, still requires the signature, and names the emergency contact", async () => {
    const ctx = {
      setTransform: jest.fn(),
      lineWidth: 1,
      lineCap: "butt",
      lineJoin: "miter",
      strokeStyle: "#111",
      beginPath: jest.fn(),
      moveTo: jest.fn(),
      lineTo: jest.fn(),
      stroke: jest.fn(),
      clearRect: jest.fn(),
    };
    HTMLCanvasElement.prototype.getContext = jest.fn(() => ctx) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.toBlob = ((callback: BlobCallback) => {
      callback(new Blob(["png"], { type: "image/png" }));
    }) as HTMLCanvasElement["toBlob"];
    HTMLCanvasElement.prototype.setPointerCapture = jest.fn();
    HTMLCanvasElement.prototype.getBoundingClientRect = () =>
      ({ width: 480, height: 240, left: 0, top: 0, right: 480, bottom: 240, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;
    clearJoinDraft("join-token");
    render(
      <ChildJoinForm
        token="join-token"
        proof="proof"
        email="ada.guardian@example.test"
        clubName="Example Dojang"
        onLeave={() => undefined}
      />,
    );
    await chooseLanguage();
    fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
    fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
    fireEvent.change(screen.getByLabelText("guardianMobile"), { target: { value: "621000000" } });
    fireEvent.change(screen.getByLabelText("childRelation"), { target: { value: "mother" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("publicationSummaryChild")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "publicationSelectAll" })).not.toBeInTheDocument();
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
    fireEvent.change(screen.getAllByLabelText("lastName")[0], { target: { value: "Keller" } });
    fireEvent.change(screen.getAllByLabelText("firstName")[0], { target: { value: "Ada" } });
    fireEvent.change(screen.getByLabelText("birthDate"), { target: { value: "2015-06-01" } });
    fireEvent.change(screen.getByLabelText("sex"), { target: { value: "F" } });
    fireEvent.change(screen.getByLabelText("nationality"), { target: { value: "LU" } });
    fireEvent.change(screen.getByLabelText("ssnNumber"), { target: { value: "2015060100103" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("publication_required")).toBeInTheDocument();
    for (const name of ["publishSocial", "publishWebpage", "publishPrint"]) {
      fireEvent.click(within(screen.getByRole("group", { name })).getByRole("radio", { name: "publicationAgree" }));
    }
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("emergencyOther")).toBeInTheDocument();
    expect(screen.getByText("childRelationHint")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "addContact" }));
    expect(screen.getByRole("option", { name: "childRelation_family_friend" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("postalCode"), { target: { value: "1234" } });
    fireEvent.change(screen.getByLabelText("locality"), { target: { value: "Exampleville" } });
    fireEvent.change(screen.getByLabelText("street"), { target: { value: "Rue des Exemples" } });
    fireEvent.change(screen.getByLabelText("houseNumber"), { target: { value: "12" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.queryByRole("checkbox", { name: /rulesAccept/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/Join\.rulesAccept/)).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "signerName" })).not.toBeInTheDocument();
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText("signature_missing")).toBeInTheDocument();
    const canvas = document.querySelector("canvas");
    if (!canvas) throw new Error("signature pad missing");
    fireEvent.pointerDown(canvas, { clientX: 8, clientY: 8, pointerId: 1 });
    fireEvent.pointerMove(canvas, { clientX: 24, clientY: 16, pointerId: 1 });
    fireEvent.pointerUp(canvas, { clientX: 24, clientY: 16, pointerId: 1 });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    expect(screen.getByText(/childRelation_mother/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "submitApplication" }));
    await waitFor(() => expect(submitChildJoin).toHaveBeenCalled());
    const sent = (submitChildJoin as jest.Mock).mock.calls[0][1] as FormData;
    expect(sent.get("rules_accepted")).toBeNull();
    expect(sent.get("signature")).toBeTruthy();
    expect(sent.get("signer_name")).toBeNull();
    expect(JSON.parse(String(sent.get("children")))[0].publication).toEqual({
      publish_social: true,
      publish_webpage: true,
      publish_print: true,
    });
  });

  it("has the emergency wording in en, fr, de, and lb", () => {
    const keys = [
      "emergencyOther",
      "childRelation",
      "childRelationHint",
      "childRelation_mother",
      "childRelation_father",
      "childRelation_grandparent",
      "childRelation_aunt_uncle",
      "childRelation_sibling",
      "childRelation_family_friend",
      "childRelation_other",
    ];
    for (const messages of [en, fr, de, lb]) {
      const join = messages.Join as Record<string, string>;
      for (const key of keys) {
        expect(join[key]).toEqual(expect.any(String));
        expect(join[key].length).toBeGreaterThan(0);
        expect(join[key]).not.toBe(key);
      }
    }
  });
});
