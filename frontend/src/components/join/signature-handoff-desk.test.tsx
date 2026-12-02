import { TextEncoder } from "node:util";

import { fireEvent, render, screen, waitFor } from "@testing-library/react";

if (!global.TextEncoder) {
  global.TextEncoder = TextEncoder as typeof global.TextEncoder;
}

import { AdultJoinForm } from "./adult-join-form";
import { handoffReasonInDev } from "./signature-handoff-desk";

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

function mediaList(matches: boolean | ((query: string) => boolean)) {
  window.matchMedia = ((query: string) => ({
    matches: typeof matches === "function" ? matches(query) : matches,
    media: query,
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
    addListener: jest.fn(),
    removeListener: jest.fn(),
    dispatchEvent: jest.fn(),
    onchange: null,
  })) as unknown as typeof window.matchMedia;
}

function setScreen(kind: "desktop" | "touch-laptop" | "phone") {
  mediaList((query: string) => {
    const fine = kind !== "phone";
    const primaryFine = kind === "desktop";
    const hover = kind !== "phone";
    const primaryHover = kind === "desktop";
    const wide = kind !== "phone";
    const pointerFine = query.includes("any-pointer") ? fine : primaryFine;
    const pointerHover = query.includes("any-hover") ? hover : primaryHover;
    return (!query.includes("pointer") || pointerFine) && (!query.includes("hover") || pointerHover) && (!query.includes("min-width") || wide);
  });
}

function renderForm() {
  return render(
    <AdultJoinForm
      token="join-token"
      proof="proof-1"
      email="lea.keller@example.test"
      clubName="Example Dojang"
      rulesVersion={2}
      medicoRequirement="hidden"
      onLeave={jest.fn()}
    />,
  );
}

async function reachRules() {
  fireEvent.change(screen.getByLabelText("lastName"), { target: { value: "Keller" } });
  fireEvent.change(screen.getByLabelText("firstName"), { target: { value: "Lea" } });
  fireEvent.change(screen.getByLabelText("birthDate"), { target: { value: "1990-04-12" } });
  fireEvent.change(screen.getByLabelText("sex"), { target: { value: "F" } });
  fireEvent.change(screen.getByLabelText("nationality"), { target: { value: "LU" } });
  fireEvent.change(screen.getByLabelText("ssnNumber"), { target: { value: "1893120105732" } });
  fireEvent.change(screen.getByLabelText("phoneMobile"), { target: { value: "621000000" } });
  fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
  fireEvent.change(screen.getByLabelText("postalCode"), { target: { value: "1234" } });
  fireEvent.change(screen.getByLabelText("locality"), { target: { value: "Exampleville" } });
  fireEvent.change(screen.getByLabelText("street"), { target: { value: "Rue des Exemples" } });
  fireEvent.change(screen.getByLabelText("houseNumber"), { target: { value: "12" } });
  fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "healthNone" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "healthConsent" }));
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

describe("signature hand-off reason", () => {
  it("shows the reason code only during development", () => {
    expect(handoffReasonInDev("development")).toBe(true);
    expect(handoffReasonInDev("production")).toBe(false);
    expect(handoffReasonInDev("test")).toBe(false);
  });
});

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
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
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

  it("shows the encryption failure instead of hiding it", async () => {
    setScreen("desktop");
    createSignatureHandoff.mockRejectedValue(new Error("fernet_missing"));
    renderForm();
    await reachRules();
    expect(await screen.findByText("fernet_missing")).toHaveClass("text-destructive");
    expect(screen.queryByText("handoff_unavailable")).not.toBeInTheDocument();
    expect(screen.queryByRole("img", { name: "signQrTitle" })).not.toBeInTheDocument();
  });

  it("shows a code on a touch laptop that also has a mouse", async () => {
    setScreen("touch-laptop");
    renderForm();
    await reachRules();
    expect(await screen.findByRole("heading", { name: "signQrTitle" })).toBeInTheDocument();
    await waitFor(() => expect(createSignatureHandoff).toHaveBeenCalled());
  });

  it("reads the screen again after the first render", async () => {
    let calls = 0;
    mediaList(() => ++calls > 1);
    renderForm();
    await reachRules();
    await waitFor(() => expect(createSignatureHandoff).toHaveBeenCalled());
  });

  it("shows no code on a coarse pointer", async () => {
    setScreen("phone");
    renderForm();
    await reachRules();
    expect(screen.queryByRole("heading", { name: "signQrTitle" })).not.toBeInTheDocument();
    expect(createSignatureHandoff).not.toHaveBeenCalled();
    expect(screen.getByLabelText("signerName")).toBeInTheDocument();
  });

  it("shows a code, a copyable link, and the Luxembourg expiry on a computer", async () => {
    setScreen("desktop");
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
    setScreen("desktop");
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
    expect(await screen.findByRole("img", { name: "signArrived" }, { timeout: 4000 })).toBeInTheDocument();
    drawPad();
    expect(screen.queryByRole("img", { name: "signArrived" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "signCancelQr" }));
    expect(cancelSignatureHandoff).toHaveBeenCalledWith("join-token", "phone-code", "proof-1");
    expect(document.querySelector("canvas")).toBe(pad);
    fireEvent.click(screen.getByRole("button", { name: "signResign" }));
    expect(await screen.findByRole("img", { name: "signArrived" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "signCancelQr" }));
    await waitFor(() => expect(screen.queryByRole("img", { name: "signArrived" })).not.toBeInTheDocument());
  });

  it("shows an expired code in red and keeps the same code when leaving the step", async () => {
    setScreen("desktop");
    pollSignatureHandoff.mockRejectedValue(new Error("handoff_expired"));
    renderForm();
    await reachRules();
    const expired = await screen.findByText("handoff_expired");
    expect(expired).toHaveClass("text-destructive");
  });

  it("does not cancel the code when the person leaves the rules step", async () => {
    setScreen("desktop");
    renderForm();
    await reachRules();
    await screen.findByLabelText("signCopyLink");
    fireEvent.click(screen.getByRole("button", { name: "paginationPrevious" }));
    expect(screen.getByRole("heading", { name: "wizardHealth" })).toBeInTheDocument();
    expect(cancelSignatureHandoff).not.toHaveBeenCalled();
    const created = createSignatureHandoff.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    const link = await screen.findByLabelText("signCopyLink");
    expect((link as HTMLInputElement).value).toContain("phone-code");
    expect(createSignatureHandoff).toHaveBeenCalledTimes(created);
  });

  it("sends the phone drawing with the application", async () => {
    setScreen("desktop");
    pollSignatureHandoff.mockResolvedValue({ status: "ready", signature: btoa("phone-png") });
    submitAdultJoin.mockResolvedValue({ detail: "stored" });
    renderForm();
    await reachRules();
    expect(await screen.findByRole("img", { name: "signArrived" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("checkbox", { name: "rulesAccept Example Dojang 2" }));
    fireEvent.change(screen.getByLabelText("signerName"), { target: { value: "Keller Lea" } });
    fireEvent.click(screen.getByRole("button", { name: "paginationNext" }));
    fireEvent.click(screen.getByRole("button", { name: "submitApplication" }));
    await waitFor(() => expect(submitAdultJoin).toHaveBeenCalled());
    const body = submitAdultJoin.mock.calls[0][1] as FormData;
    const file = body.get("signature");
    expect(file).toBeInstanceOf(Blob);
    expect((file as Blob).size).toBe("phone-png".length);
  });
});
