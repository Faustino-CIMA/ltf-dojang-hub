import { fireEvent, render, screen } from "@testing-library/react";

import { apiRequest } from "@/lib/api";

import { AdminNoticeBell } from "./picture-review-panel";

const push = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
}));

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
  useLocale: () => "en",
}));

jest.mock("@/lib/api", () => ({
  API_URL: "http://localhost",
  apiRequest: jest.fn(),
}));

const request = apiRequest as jest.Mock;

describe("AdminNoticeBell fee reminders", () => {
  beforeEach(() => {
    push.mockReset();
    request.mockReset();
  });

  it("lists a fee reminder and opens billing", async () => {
    request.mockResolvedValue([
      { id: 4, kind: "fee_reminder", member_id: null, name: "", club_id: 2 },
    ]);
    render(<AdminNoticeBell />);
    fireEvent.click(await screen.findByRole("button", { name: "noticesLabel" }));
    fireEvent.click(await screen.findByRole("button", { name: "noticeFeeReminder" }));
    expect(push).toHaveBeenCalledWith("/en/dashboard/club/billing");
  });
});
