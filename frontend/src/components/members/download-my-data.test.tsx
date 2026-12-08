import { fireEvent, render, screen, waitFor } from "@testing-library/react";

jest.mock("next-intl", () => ({
  useTranslations: () => (key: string) => key,
}));

jest.mock("@/lib/auth", () => ({
  getToken: () => "token",
}));

jest.mock("@/lib/active-desk", () => ({
  readActiveDeskHeader: () => "club_admin:1",
}));

import { DownloadMyData } from "./download-my-data";

describe("DownloadMyData", () => {
  const fetchMock = jest.fn<Promise<{ ok: boolean; blob: () => Promise<Blob> }>, [RequestInfo | URL]>(() =>
    Promise.resolve({
      ok: true,
      blob: () => Promise.resolve(new Blob(["file"])),
    }),
  );

  beforeEach(() => {
    fetchMock.mockClear();
    global.fetch = fetchMock as unknown as typeof fetch;
    global.URL.createObjectURL = jest.fn(() => "blob:file");
    global.URL.revokeObjectURL = jest.fn();
  });

  it("hides the full-number choice from the member", () => {
    render(<DownloadMyData memberId={4} locale="en" minor={false} />);
    fireEvent.click(screen.getByRole("button", { name: "myDataButton" }));
    expect(screen.queryByRole("checkbox", { name: "myDataIncludeNumber" })).not.toBeInTheDocument();
  });

  it("sends the full number only when the club admin chooses it", async () => {
    render(<DownloadMyData memberId={4} locale="en" minor={false} admin />);
    fireEvent.click(screen.getByRole("button", { name: "myDataAdminButton" }));
    fireEvent.click(screen.getByRole("button", { name: "myDataXlsx" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(String(fetchMock.mock.calls[0][0])).not.toContain("include_number=1");
    fireEvent.click(screen.getByRole("checkbox", { name: "myDataIncludeNumber" }));
    fireEvent.click(screen.getByRole("button", { name: "myDataXlsx" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(String(fetchMock.mock.calls[1][0])).toContain("include_number=1");
    expect(String(fetchMock.mock.calls[1][0])).toContain("/api/members/4/my-data/");
  });
});
