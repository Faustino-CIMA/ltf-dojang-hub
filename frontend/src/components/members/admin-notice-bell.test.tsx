import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { apiRequest } from "@/lib/api";

import { AdminNoticeBell } from "./picture-review-panel";

const push = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values ? `${key} ${Object.values(values).join(" ")}` : key,
  useLocale: () => "en",
}));

jest.mock("@/lib/api", () => ({
  API_URL: "http://localhost",
  apiRequest: jest.fn(),
}));

jest.mock("@/lib/disciplinary-api", () => ({
  getClubDisciplinaryAccess: jest.fn(async () => ({ can_read_cases: false })),
}));

const request = apiRequest as jest.Mock;

describe("AdminNoticeBell desk scope", () => {
  beforeEach(() => {
    push.mockReset();
    request.mockReset();
  });

  it("lists a fee reminder on the club desk and opens billing", async () => {
    request.mockResolvedValue([{ id: 4, kind: "fee_reminder", member_id: null, name: "", club_id: 2 }]);
    render(<AdminNoticeBell namespace="ClubAdmin" />);
    fireEvent.click(await screen.findByRole("button", { name: "noticesLabel" }));
    fireEvent.click(await screen.findByRole("button", { name: "noticeFeeReminder" }));
    expect(push).toHaveBeenCalledWith("/en/dashboard/club/billing");
  });

  it("does not list a fee reminder on the LTF Admin desk", async () => {
    request.mockResolvedValue([
      { id: 4, kind: "fee_reminder", member_id: null, name: "", club_id: 2 },
      { id: 5, kind: "picture_review", member_id: 9, name: "Young Ada", club_id: 2 },
    ]);
    render(<AdminNoticeBell namespace="LtfAdmin" />);
    fireEvent.click(await screen.findByRole("button", { name: "noticesLabel" }));
    expect(await screen.findByRole("button", { name: "noticePictureReview Young Ada" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "noticeFeeReminder" })).not.toBeInTheDocument();
  });

  it("lists a prepaid license on the finance desk as an info notice", async () => {
    request.mockResolvedValue([
      {
        id: "finance-scheduled_licenses-2027",
        kind: "finance_attention",
        key: "scheduled_licenses",
        count: 3,
        year: 2027,
        severity: "info",
        href: "/dashboard/ltf-finance/orders?issue=scheduled_licenses",
        member_id: null,
        name: "",
        club_id: null,
      },
    ]);
    render(<AdminNoticeBell audience="finance" />);
    const bell = await screen.findByRole("button", { name: "noticesLabel" });
    expect(bell.querySelector(".badge-info")).not.toBeNull();
    fireEvent.click(bell);
    const scheduled = await screen.findByRole("button", { name: "scheduledLicensesLine 3 2027" });
    expect(scheduled.querySelector(".bg-link")).not.toBeNull();
    fireEvent.click(scheduled);
    expect(push).toHaveBeenCalledWith("/en/dashboard/ltf-finance/orders?issue=scheduled_licenses");
  });

  it("refetches notices when the active desk changes", async () => {
    request.mockResolvedValueOnce([{ id: 4, kind: "fee_reminder", member_id: null, name: "", club_id: 2 }]);
    request.mockResolvedValueOnce([]);
    render(<AdminNoticeBell namespace="ClubAdmin" />);
    expect(await screen.findByText("1")).toBeInTheDocument();
    window.dispatchEvent(new Event("desk-changed"));
    await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.queryByText("1")).not.toBeInTheDocument());
  });

  it("refetches notices when a cancellation is approved in another tab", async () => {
    request.mockResolvedValueOnce([]);
    request.mockResolvedValueOnce([
      {
        id: 8,
        kind: "license_cancellation_approved",
        member_id: null,
        name: "",
        club_id: 2,
      },
    ]);
    render(<AdminNoticeBell namespace="ClubAdmin" />);
    await waitFor(() => expect(request).toHaveBeenCalledTimes(1));
    window.dispatchEvent(
      new CustomEvent("ltf-desk-refresh", { detail: { topic: "license-cancellation", at: Date.now() } }),
    );
    await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("1")).toBeInTheDocument();
  });
});
