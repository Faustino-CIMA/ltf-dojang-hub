import { birthAgrees, joinSsnError, ssnInputMode } from "./ssn-check";

describe("join social security check", () => {
  it("accepts the Luxembourg fixture only with its own birth date", () => {
    expect(birthAgrees("LU", "1893120105732", "1893-12-01")).toBe(true);
    expect(birthAgrees("LU", "1893120105732", "1893-12-02")).toBe(false);
    expect(joinSsnError("LU", "1893 1201 057 32", "1893-12-01")).toBe("");
    expect(joinSsnError("LU", "1893120105733", "1893-12-01")).toBe("ssn_invalid");
    expect(joinSsnError("LU", "1893120105732", "1893-12-02")).toBe("birth_mismatch");
    expect(joinSsnError("LU", "   ", "1893-12-01")).toBe("ssn_invalid");
  });

  it("follows the server date rules for Germany, France, and Belgium", () => {
    expect(birthAgrees("DE", "65170839J081", "1939-08-17")).toBe(true);
    expect(birthAgrees("DE", "65170839J081", "1939-08-18")).toBe(false);
    expect(joinSsnError("DE", "A123456789", "1990-01-01")).toBe("health_card");
    expect(birthAgrees("FR", "151024610204325", "1951-02-10")).toBe(true);
    expect(birthAgrees("FR", "151024610204325", "1951-03-10")).toBe(false);
    expect(birthAgrees("BE", "42012205181", "1942-01-22")).toBe(true);
    expect(birthAgrees("BE", "42012205181", "2042-01-22")).toBe(false);
  });

  it("asks for digits only when the country number has no letter", () => {
    expect(ssnInputMode("LU")).toBe("numeric");
    expect(ssnInputMode("BE")).toBe("numeric");
    expect(ssnInputMode("FR")).toBeUndefined();
    expect(ssnInputMode("DE")).toBeUndefined();
  });
});
