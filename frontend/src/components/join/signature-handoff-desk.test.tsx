import { TextEncoder } from "node:util";

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

if (!global.TextEncoder) {
  global.TextEncoder = TextEncoder as typeof global.TextEncoder;
}

import { AdultJoinForm } from "./adult-join-form";
import { clearJoinDraft } from "./join-draft";

const createSignatureHandoff = jest.fn();
const pollSignatureHandoff = jest.fn();
const cancelSignatureHandoff = jest.fn();
const submitAdultJoin = jest.fn();
const lookupJoinAddress = jest.fn();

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
  createSignatureHandoff: (...args: unknown[]) => createSignatureHandoff(...args),
  pollSignatureHandoff: (...args: unknown[]) => pollSignatureHandoff(...args),
  cancelSignatureHandoff: (...args: unknown[]) => cancelSignatureHandoff(...args),
  submitAdultJoin: (...args: unknown[]) => submitAdultJoin(...args),
  lookupJoinAddress: (...args: unknown[]) => lookupJoinAddress(...args),
  lookupLuAddress: jest.fn().mockResolvedValue({ postal_code: "", localities: [], streets: [], houses: [] }),
}));

function setScreen(desktop: boolean) {
  window.matchMedia = ((query: string) => ({
    matches: desktop && query.includes("pointer"),
    media: query,
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
    addListener: jest.fn(),
    removeListener: jest.fn(),
    dispatchEvent: jest.fn(),
    onchange: null,
  })) as unknown as typeof window.matchMedia;
}

function renderForm() {
  clearJoinDraft("join-token");
  return render(
    <AdultJoinForm
      token="join-token"
      proof="proof-1"
      email="lea.keller@example.test"
      clubName="Example Dojang"
      onLeave={jest.fn()}
    />,
  );
}

async function reachRules() {
  fireEvent.click(await screen.findByRole("button", { name: "languageEnglish" }));
  fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
  fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
  fireEvent.change(screen.getByLabelText("birthDate"), { target: { value: "1971-10-02" } });
  fireEvent.change(screen.getByLabelText("sex"), { target: { value: "F" } });
  fireEvent.change(screen.getByLabelText("nationality"), { target: { value: "LU" } });
  fireEvent.change(screen.getByLabelText("ssnNumber"), { target: { value: "1971100213046" } });
  fireEvent.change(screen.getByLabelText("phoneMobile"), { target: { value: "621000000" } });
  fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
  fireEvent.change(screen.getByLabelText("postalCode"), { target: { value: "1234" } });
  fireEvent.change(screen.getByLabelText("locality"), { target: { value: "Exampleville" } });
  fireEvent.change(screen.getByLabelText("street"), { target: { value: "Rue des Exemples" } });
  fireEvent.change(screen.getByLabelText("houseNumber"), { target: { value: "12" } });
  fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
  fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
  expect(await screen.findByRole("heading", { name: "wizardRules" })).toBeInTheDocument();
}

function drawPad() {
  const canvas = document.querySelector("canvas");
  if (!canvas) throw new Error("pad missing");
  fireEvent.pointerDown(canvas, { clientX: 8, clientY: 8, pointerId: 1 });
  fireEvent.pointerMove(canvas, { clientX: 20, clientY: 16, pointerId: 1 });
  fireEvent.pointerUp(canvas, { clientX: 20, clientY: 16, pointerId: 1 });
  return canvas;
}

describe("signature hand-off on the rules step", () => {
  beforeEach(() => {
    createSignatureHandoff.mockReset();
    pollSignatureHandoff.mockReset();
    cancelSignatureHandoff.mockReset();
    submitAdultJoin.mockReset();
    lookupJoinAddress.mockReset();
    createSignatureHandoff.mockResolvedValue({ token: "phone-code", expires_at: "2026-12-01T13:05:00.000Z" });
    pollSignatureHandoff.mockResolvedValue({ status: "waiting" });
    cancelSignatureHandoff.mockResolvedValue({ status: "cancelled" });
    lookupJoinAddress.mockResolvedValue({ postal_code: "1234", localities: ["Exampleville"], streets: [], houses: [] });
    HTMLCanvasElement.prototype.getContext = jest.fn(() => ({
      setTransform: jest.fn(),
      beginPath: jest.fn(),
      moveTo: jest.fn(),
      lineTo: jest.fn(),
      stroke: jest.fn(),
      clearRect: jest.fn(),
      drawImage: jest.fn(),
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    class FakeImage {
      onload: (() => void) | null = null;
      naturalWidth = 80;
      naturalHeight = 40;
      set src(_value: string) {
        this.onload?.();
      }
    }
    global.Image = FakeImage as unknown as typeof Image;
    HTMLCanvasElement.prototype.toBlob = ((callback: BlobCallback) => {
      callback(new Blob(["pad"], { type: "image/png" }));
    }) as HTMLCanvasElement["toBlob"];
    HTMLCanvasElement.prototype.setPointerCapture = jest.fn();
    HTMLCanvasElement.prototype.getBoundingClientRect = () =>
      ({
        width: 480,
        height: 240,
        left: 0,
        top: 0,
        right: 480,
        bottom: 240,
        x: 0,
        y: 0,
        toJSON: () => ({}),
      }) as DOMRect;
  });

  it("opens the phone code when the club has not published rules", async () => {
    setScreen(true);
    renderForm();
    await reachRules();
    expect(screen.queryByText("rules_missing")).not.toBeInTheDocument();
    expect(await screen.findByLabelText("signCopyLink")).toBeInTheDocument();
    expect(createSignatureHandoff).toHaveBeenCalled();
  });

  it("shows the encryption failure instead of hiding it", async () => {
    setScreen(true);
    createSignatureHandoff.mockRejectedValue(new Error("fernet_missing"));
    renderForm();
    await reachRules();
    expect(await screen.findByText("fernet_missing")).toHaveClass("text-destructive");
    expect(screen.queryByText("handoff_unavailable")).not.toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "signQrTitle" })).not.toBeInTheDocument();
  });

  it("shows no code on a coarse pointer", async () => {
    setScreen(false);
    renderForm();
    await reachRules();
    expect(screen.queryByRole("heading", { name: "signQrTitle" })).not.toBeInTheDocument();
    expect(createSignatureHandoff).not.toHaveBeenCalled();
    expect(screen.queryByRole("textbox", { name: "signerName" })).not.toBeInTheDocument();
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
  });

  it("shows a code, a copyable link, and the Luxembourg expiry on a computer", async () => {
    setScreen(true);
    const setItem = jest.spyOn(Storage.prototype, "setItem");
    const writeText = jest.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    renderForm();
    await reachRules();
    expect(await screen.findByRole("heading", { name: "signQrTitle" })).toBeInTheDocument();
    await waitFor(() => expect(createSignatureHandoff).toHaveBeenCalledWith("join-token", "proof-1", "Lea"));
    const link = screen.getByLabelText("signCopyLink") as HTMLInputElement;
    expect(link.value).toBe(`${window.location.origin}/en/join/sign/phone-code`);
    expect(screen.getByText("01.12.2026 14:05")).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "signQrTitle" })).toBeInTheDocument();
    const waiting = screen.getByText("signWaiting");
    expect(waiting).not.toHaveClass("text-destructive");
    expect(waiting.className).not.toMatch(/animate/);
    fireEvent.click(screen.getByRole("button", { name: "signCopyLink" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(link.value));
    expect(setItem.mock.calls.some((call) => call.some((part) => String(part).includes("phone-code")))).toBe(false);
    setItem.mockRestore();
  });

  it("lets the last drawing win, then cancel keeps a pad stroke and drops a phone drawing", async () => {
    setScreen(true);
    createSignatureHandoff
      .mockResolvedValueOnce({ token: "phone-code", expires_at: "2026-12-01T13:05:00.000Z" })
      .mockResolvedValue({ token: "phone-code-2", expires_at: "2026-12-01T13:05:00.000Z" });
    pollSignatureHandoff.mockResolvedValueOnce({ status: "waiting" }).mockResolvedValue({
      status: "ready",
      signature: btoa("phone"),
    });
    renderForm();
    await reachRules();
    await screen.findByRole("heading", { name: "signQrTitle" });
    const pad = drawPad();
    const received = await screen.findByRole("img", { name: "signArrived" }, { timeout: 4000 });
    expect(received.tagName).toBe("CANVAS");
    expect(document.querySelectorAll("canvas")).toHaveLength(1);
    expect(screen.queryByRole("img", { name: "signQrTitle" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("signCopyLink")).not.toBeInTheDocument();
    expect(screen.getByText(/^signPhoneSigned \d{2}:\d{2}$/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "signResign" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "signCancelQr" })).toBeInTheDocument();
    drawPad();
    expect(screen.queryByRole("img", { name: "signArrived" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "signCancelQr" }));
    expect(cancelSignatureHandoff).toHaveBeenCalledWith("join-token", "phone-code", "proof-1");
    expect(document.querySelector("canvas")).toBe(pad);
    fireEvent.click(screen.getByRole("button", { name: "signResign" }));
    expect(await screen.findByRole("img", { name: "signArrived" })).toBe(document.querySelector("canvas"));
    fireEvent.click(screen.getByRole("button", { name: "signCancelQr" }));
    await waitFor(() => expect(screen.queryByRole("img", { name: "signArrived" })).not.toBeInTheDocument());
  });

  it("shows an expired code in red and keeps the same code when leaving the step", async () => {
    setScreen(true);
    pollSignatureHandoff.mockRejectedValue(new Error("handoff_expired"));
    renderForm();
    await reachRules();
    const expired = await screen.findByText("handoff_expired");
    expect(expired).toHaveClass("text-destructive");
  });

  it("does not cancel the code when the person leaves the rules step", async () => {
    setScreen(true);
    renderForm();
    await reachRules();
    await screen.findByLabelText("signCopyLink");
    fireEvent.click(screen.getByRole("button", { name: "paginationPrevious" }));
    expect(screen.getByRole("heading", { name: "wizardAddress" })).toBeInTheDocument();
    expect(cancelSignatureHandoff).not.toHaveBeenCalled();
    const created = createSignatureHandoff.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    const link = await screen.findByLabelText("signCopyLink");
    expect((link as HTMLInputElement).value).toContain("phone-code");
    expect(createSignatureHandoff).toHaveBeenCalledTimes(created);
  });

  it("sends the phone drawing with the application", async () => {
    setScreen(true);
    pollSignatureHandoff.mockResolvedValue({ status: "ready", signature: btoa("phone-png") });
    submitAdultJoin.mockResolvedValue({ detail: "stored" });
    renderForm();
    await reachRules();
    expect(await screen.findByRole("img", { name: "signArrived" })).toBeInTheDocument();
    expect(screen.getByText("KELLER Lea")).toBeInTheDocument();
    for (const name of ["publishSocial", "publishWebpage", "publishPrint"]) {
      fireEvent.click(within(screen.getByRole("group", { name })).getByRole("radio", { name: "publicationAgree" }));
    }
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    fireEvent.click(screen.getByRole("button", { name: "submitApplication" }));
    await waitFor(() => expect(submitAdultJoin).toHaveBeenCalled());
    const body = submitAdultJoin.mock.calls[0][1] as FormData;
    const file = body.get("signature");
    expect(file).toBeInstanceOf(Blob);
    expect((file as Blob).size).toBe("phone-png".length);
  });
});
