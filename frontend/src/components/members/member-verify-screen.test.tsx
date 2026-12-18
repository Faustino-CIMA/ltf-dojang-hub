import type { ReactNode } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { MemberVerifyScreen } from "./member-verify-screen";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: ReactNode; href: string }) => <a href={href}>{children}</a>,
}));

jest.mock("next-intl", () => {
  const translate = (key: string, values?: Record<string, string>) =>
    values?.date ? `${key} ${values.date}` : key;
  return { useTranslations: () => translate };
});

jest.mock("@/lib/member-verification", () => ({
  getMemberVerification: jest.fn(),
  getCardChallenge: jest.fn(),
  compareMemberCard: jest.fn(),
  compareCardChallenge: jest.fn(),
  unlockMemberCard: jest.fn(),
}));

jest.mock("@/lib/camera-capture", () => ({
  openCamera: jest.fn(() => Promise.resolve({ getTracks: () => [] })),
  attachCameraPreview: jest.fn(() => Promise.resolve()),
  stopMediaStream: jest.fn(),
  isCameraDenied: jest.fn(() => false),
}));

jest.mock("@/lib/card-ocr", () => ({
  readCardOnDevice: jest.fn(),
  releaseCardReader: jest.fn(),
}));

const verification = jest.requireMock("@/lib/member-verification") as {
  getMemberVerification: jest.Mock;
  unlockMemberCard: jest.Mock;
};

function phoneWidth() {
  window.matchMedia = jest.fn().mockImplementation(() => ({
    matches: true,
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
  }));
  window.requestAnimationFrame = (callback) => {
    callback(0);
    return 1;
  };
  window.cancelAnimationFrame = () => undefined;
}

describe("MemberVerifyScreen on a phone", () => {
  beforeEach(() => {
    phoneWidth();
    verification.getMemberVerification.mockReset();
  });

  it("asks for the number and does not introduce the scan", async () => {
    verification.getMemberVerification.mockResolvedValue({
      verified: false,
      has_number: false,
      verified_at: null,
      country: "",
    });
    render(<MemberVerifyScreen memberId={4} locale="en" backHref="/en/dashboard/club/members/4" />);
    expect(await screen.findByText("noNumber")).toBeInTheDocument();
    expect(screen.queryByText("intro")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "enterNumber" })).toHaveAttribute(
      "href",
      "/en/dashboard/club/members/4?edit=1&focus=ssn",
    );
  });

  it("shows the confirmation card and keeps unlock closed until it is opened", async () => {
    verification.getMemberVerification.mockResolvedValue({
      verified: true,
      has_number: true,
      verified_at: "2026-11-29T13:05:00.000Z",
      country: "LU",
    });
    verification.unlockMemberCard.mockResolvedValue({ verified: false });
    render(<MemberVerifyScreen memberId={4} locale="en" backHref="/en/dashboard/club/members/4" />);
    expect(await screen.findByRole("heading", { name: "verifiedTitle" })).toBeInTheDocument();
    expect(screen.getByText("verifiedBody")).toBeInTheDocument();
    expect(screen.getByText(/verifiedOn 29.11.2026/)).toBeInTheDocument();
    const card = document.querySelector("[data-verified-card='true']");
    expect(card?.querySelector("a")).toHaveAttribute("href", "/en/dashboard/club/members/4");
    expect(card?.querySelector("a")).toHaveTextContent("back");
    expect(card?.querySelector("svg")).not.toBeNull();
    expect(screen.queryByText("intro")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("unlockReason")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "unlockAsk" }));
    expect(screen.getByLabelText("unlockReason")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "unlockSubmit" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "unlockCancel" }));
    expect(screen.queryByLabelText("unlockReason")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "unlockAsk" }));
    fireEvent.change(screen.getByLabelText("unlockReason"), { target: { value: "Wrong member" } });
    fireEvent.click(screen.getByRole("button", { name: "unlockSubmit" }));
    expect(await screen.findByText("unlocked", { exact: true })).toBeInTheDocument();
    await waitFor(() => expect(verification.unlockMemberCard).toHaveBeenCalledWith(4, "Wrong member"));
  });

  it("shows the camera once the number is stored and the member is not verified", async () => {
    verification.getMemberVerification.mockResolvedValue({
      verified: false,
      has_number: true,
      verified_at: null,
      country: "LU",
    });
    render(<MemberVerifyScreen memberId={4} locale="en" backHref="/en/dashboard/club/members/4" />);
    expect(await screen.findByRole("button", { name: "capture" })).toBeInTheDocument();
    expect(screen.getByText("intro")).toBeInTheDocument();
  });
});
