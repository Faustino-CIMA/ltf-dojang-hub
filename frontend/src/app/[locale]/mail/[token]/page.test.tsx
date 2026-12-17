import { render, screen, waitFor } from "@testing-library/react";

import MailWebViewPage from "./page";

jest.mock("next/navigation", () => ({
  useParams: () => ({ token: "1:signed-mail-token", locale: "fr" }),
}));

jest.mock("@/lib/api", () => ({
  API_URL: "https://api.example.test",
}));

describe("the mail page shows the language it was opened in", () => {
  it("loads the French message from the API", async () => {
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
});
