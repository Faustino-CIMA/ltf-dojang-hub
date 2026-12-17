import { rewriteApiRequest } from "./public-api-route";

const TOKEN = "1:signed-mail-token";

describe("a mail API request is not given a locale prefix", () => {
  it("sends /api/mail to the backend and keeps the language", () => {
    expect(
      rewriteApiRequest(`/api/mail/${TOKEN}/`, "?lang=fr", "https://api.example.test", "app.example.test"),
    ).toBe(`https://api.example.test/api/mail/${TOKEN}/?lang=fr`);
  });

  it("drops a locale that was placed in front of /api/mail", () => {
    expect(
      rewriteApiRequest(`/fr/api/mail/${TOKEN}/`, "?lang=fr", "https://api.example.test", "app.example.test"),
    ).toBe(`https://api.example.test/api/mail/${TOKEN}/?lang=fr`);
    expect(
      rewriteApiRequest(`/en/api/mail/${TOKEN}/`, "?lang=de", "https://api.example.test", "app.example.test"),
    ).toBe(`https://api.example.test/api/mail/${TOKEN}/?lang=de`);
  });

  it("does not treat a page as an API request", () => {
    expect(rewriteApiRequest("/fr/mail/token", "", "https://api.example.test", "app.example.test")).toBeNull();
    expect(rewriteApiRequest("/login", "", "https://api.example.test", "app.example.test")).toBeNull();
  });

  it("stays on this host without a locale prefix when the API is served here", () => {
    expect(rewriteApiRequest("/api/mail/token/", "?lang=lb", "", "app.example.test")).toBe("pass");
    expect(
      rewriteApiRequest("/api/mail/token/", "?lang=lb", "https://app.example.test", "app.example.test"),
    ).toBe("pass");
  });
});
