import { render, screen, waitFor } from "@testing-library/react";

import MailWebViewPage from "./page";

const useParams = jest.fn();

jest.mock("next/navigation", () => ({
  useParams: () => useParams(),
}));

jest.mock("@/lib/api", () => ({
  API_URL: "https://api.example.test",
}));

describe("the mail page shows the language it was opened in", () => {
  beforeEach(() => {
    useParams.mockReturnValue({ token: "1:signed-mail-token", locale: "fr" });
  });

  it("loads the French message from a raw token", async () => {
    const fetchMock = jest.fn().mockResolvedValue({
      json: async () => ({ ok: true, html: "<p>Vérifiez votre e-mail</p>", message: "" }),
    });
    global.fetch = fetchMock as unknown as typeof fetch;
    render(<MailWebViewPage />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "https://api.example.test/api/mail/1%3Asigned-mail-token/?lang=fr",
      );
    });
    const frame = await screen.findByTitle("Email");
    expect(frame).toHaveAttribute("srcdoc", "<p>Vérifiez votre e-mail</p>");
  });

  it("does not encode an already encoded token a second time", async () => {
    useParams.mockReturnValue({ token: "2%3A1xeFSA%3AAb-IXvVczUd6UwnRl1tMyoG0", locale: "fr" });
    const fetchMock = jest.fn().mockResolvedValue({
      json: async () => ({ ok: true, html: "<p>Vérifiez votre e-mail</p>", message: "" }),
    });
    global.fetch = fetchMock as unknown as typeof fetch;
    render(<MailWebViewPage />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "https://api.example.test/api/mail/2%3A1xeFSA%3AAb-IXvVczUd6UwnRl1tMyoG0/?lang=fr",
      );
    });
    expect(fetchMock.mock.calls[0][0]).not.toContain("%253A");
  });
});
