import { fireEvent, render, screen } from "@testing-library/react";

import { MemberFormPanel } from "@/components/club-admin/member-form-panel";
import type { Member } from "@/lib/club-admin-api";
import frenchMessages from "../../messages/fr.json";
import luxembourgishMessages from "../../messages/lb.json";

import { AdultJoinForm } from "./adult-join-form";
import { clearJoinDraft } from "./join-draft";

type Catalog = Record<string, Record<string, string>>;

const mockFrench = frenchMessages as Catalog;
const mockLuxembourgish = luxembourgishMessages as Catalog;
const mockState: { locale: "fr" | "lb"; messages: Catalog } = {
  locale: "fr",
  messages: mockFrench,
};

jest.mock("next-intl", () => ({
  useLocale: () => mockState.locale,
  useTranslations: (namespace: string) => (key: string) => mockState.messages[namespace]?.[key] ?? key,
}));

jest.mock("next/navigation", () => ({
  usePathname: () => "/fr/join/example",
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("@/lib/club-admin-api", () => ({
  updateMember: jest.fn(),
  createMember: jest.fn(),
  getClubs: jest.fn(),
}));

function setMessages(locale: "fr" | "lb") {
  mockState.locale = locale;
  mockState.messages = locale === "lb" ? mockLuxembourgish : mockFrench;
}

beforeAll(() => {
  HTMLElement.prototype.hasPointerCapture = () => false;
  HTMLElement.prototype.setPointerCapture = () => undefined;
  HTMLElement.prototype.releasePointerCapture = () => undefined;
  HTMLElement.prototype.scrollIntoView = () => undefined;
  global.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});

const member = {
  id: 7,
  user: null,
  club: 3,
  first_name: "Lea",
  last_name: "KELLER",
  usual_name: "",
  sex: "M",
  email: "lea.keller@example.test",
  wt_licenseid: "",
  ltf_licenseid: "LTF-1001",
  date_of_birth: "2015-03-14",
  belt_rank: "10th Kup",
  primary_license_role: "",
  secondary_license_role: "",
  social_security_number: "",
  social_security_country: "LU",
  nationality_1: "LU",
  nationality_2: "",
  card_verified: false,
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
} as Member;

describe("sex labels", () => {
  it("shows Masculin on the French join form and not Homme", async () => {
    clearJoinDraft("join-token");
    setMessages("fr");
    render(
      <AdultJoinForm
        token="join-token"
        proof="cookie"
        email="lea.keller@example.test"
        clubName="Example Dojang"
        onLeave={() => undefined}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Français" }));
    expect(screen.getByRole("option", { name: "Masculin" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Féminin" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Homme" })).not.toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Femme" })).not.toBeInTheDocument();
  });

  it("shows Männlech on the Luxembourgish club member form", () => {
    setMessages("lb");
    render(
      <MemberFormPanel
        open
        mode="edit"
        member={member}
        clubs={[]}
        selectedClubId={3}
        onClose={() => undefined}
        onSaved={() => undefined}
      />,
    );
    expect(screen.getByRole("button", { name: "Geschlecht" })).toHaveTextContent("Männlech");
    expect(screen.queryByText("Mann")).not.toBeInTheDocument();
  });
});
