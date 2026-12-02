import { fireEvent, render, screen } from "@testing-library/react";

import { PhoneSignPage } from "./phone-sign-page";

const getSignatureHandoff = jest.fn();
const submitSignatureHandoff = jest.fn();

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, string | number>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("next/navigation", () => ({
  usePathname: () => "/en/join/sign/handoff-token",
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock("@/lib/clubmgmt-api", () => ({
  getSignatureHandoff: (...args: unknown[]) => getSignatureHandoff(...args),
  submitSignatureHandoff: (...args: unknown[]) => submitSignatureHandoff(...args),
}));

const page = {
  club_name: "Example Dojang",
  first_name: "Lea",
  rules_sentence: "I accept the Règlement d'ordre intérieur du Example Dojang, version 2.",
  expires_at: "2026-12-01T18:00:00.000Z",
  status: "open",
};

function installCanvas() {
  const previousContext = HTMLCanvasElement.prototype.getContext;
  const previousBlob = HTMLCanvasElement.prototype.toBlob;
  const previousCapture = HTMLCanvasElement.prototype.setPointerCapture;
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
    ({ width: 320, height: 200, left: 0, top: 0, right: 320, bottom: 200, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;
  return () => {
    HTMLCanvasElement.prototype.getContext = previousContext;
    HTMLCanvasElement.prototype.toBlob = previousBlob;
    HTMLCanvasElement.prototype.setPointerCapture = previousCapture;
  };
}

describe("phone signing page", () => {
  beforeEach(() => {
    getSignatureHandoff.mockReset();
    submitSignatureHandoff.mockReset();
    getSignatureHandoff.mockResolvedValue(page);
    submitSignatureHandoff.mockResolvedValue({ detail: "signature_stored" });
    HTMLCanvasElement.prototype.getContext = jest.fn(() => null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
  });

  it("shows the club, the first name, and the rules sentence, and nothing else", async () => {
    render(<PhoneSignPage token="handoff-token" />);
    expect(await screen.findByRole("heading", { name: "Example Dojang" })).toBeInTheDocument();
    expect(screen.getByText("Lea")).toBeInTheDocument();
    expect(screen.getByText(page.rules_sentence)).toBeInTheDocument();
    expect(screen.getByText("signPhoneLead Example Dojang")).toBeInTheDocument();
    expect(screen.queryByLabelText("signerName")).not.toBeInTheDocument();
    expect(screen.queryByText(/lea\.keller@example\.test/)).not.toBeInTheDocument();
    expect(screen.queryByText("1893120105732")).not.toBeInTheDocument();
    expect(document.querySelector("[class*='sticky']")).not.toBeNull();
    expect(getSignatureHandoff).toHaveBeenCalledWith("handoff-token", "en");
  });

  it("blocks Done until there is ink", async () => {
    render(<PhoneSignPage token="handoff-token" />);
    await screen.findByRole("heading", { name: "Example Dojang" });
    fireEvent.click(screen.getByRole("button", { name: "signPhoneDone" }));
    expect(screen.getByText("signature_missing")).toBeInTheDocument();
    expect(submitSignatureHandoff).not.toHaveBeenCalled();
  });

  it("sends the drawing and says to go back to the computer", async () => {
    const restore = installCanvas();
    const setItem = jest.spyOn(Storage.prototype, "setItem");
    try {
      render(<PhoneSignPage token="handoff-token" />);
      await screen.findByRole("heading", { name: "Example Dojang" });
      const canvas = document.querySelector("canvas");
      if (!canvas) throw new Error("pad missing");
      fireEvent.pointerDown(canvas, { clientX: 8, clientY: 8, pointerId: 1 });
      fireEvent.pointerMove(canvas, { clientX: 24, clientY: 16, pointerId: 1 });
      fireEvent.pointerUp(canvas, { clientX: 24, clientY: 16, pointerId: 1 });
      fireEvent.click(screen.getByRole("button", { name: "signPhoneDone" }));
      expect(await screen.findByText("signPhoneReturn")).toBeInTheDocument();
      expect(submitSignatureHandoff).toHaveBeenCalledWith("handoff-token", expect.any(Blob));
      expect(screen.queryByLabelText("signerName")).not.toBeInTheDocument();
      expect(setItem.mock.calls.some((call) => call.some((part) => String(part).includes("handoff-token") || String(part).includes("Lea")))).toBe(false);
    } finally {
      setItem.mockRestore();
      restore();
    }
  });

  it.each(["handoff_expired", "handoff_cancelled", "handoff_invalid", "handoff_unavailable"])(
    "shows %s and no signature pad",
    async (code) => {
      getSignatureHandoff.mockRejectedValue(new Error(code));
      render(<PhoneSignPage token="handoff-token" />);
      expect(await screen.findByText(code)).toHaveClass("text-destructive");
      expect(document.querySelector("canvas")).toBeNull();
      expect(screen.queryByText("Lea")).not.toBeInTheDocument();
    },
  );

  it("treats an already used code as used", async () => {
    getSignatureHandoff.mockResolvedValue({ ...page, status: "used" });
    render(<PhoneSignPage token="handoff-token" />);
    expect(await screen.findByText("handoff_used")).toBeInTheDocument();
    expect(document.querySelector("canvas")).toBeNull();
  });

  it("shows a server refusal in red and keeps the pad", async () => {
    const restore = installCanvas();
    submitSignatureHandoff.mockRejectedValue(new Error("file_too_large"));
    try {
      render(<PhoneSignPage token="handoff-token" />);
      await screen.findByRole("heading", { name: "Example Dojang" });
      const canvas = document.querySelector("canvas");
      if (!canvas) throw new Error("pad missing");
      fireEvent.pointerDown(canvas, { clientX: 4, clientY: 4, pointerId: 1 });
      fireEvent.pointerMove(canvas, { clientX: 12, clientY: 10, pointerId: 1 });
      fireEvent.pointerUp(canvas);
      fireEvent.click(screen.getByRole("button", { name: "signPhoneDone" }));
      expect(await screen.findByText("file_too_large")).toHaveClass("text-destructive");
      expect(document.querySelector("canvas")).not.toBeNull();
    } finally {
      restore();
    }
  });
});
