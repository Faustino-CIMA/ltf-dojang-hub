import { dobCode, emailCode, nameCode, phoneCode, postalProblem } from "@/lib/person-data";

describe("person data rules", () => {
  it("accepts a name and refuses an email, digits, and a bad initial", () => {
    expect(nameCode("Jean-Luc")).toBeNull();
    expect(nameCode("Müller")).toBeNull();
    expect(nameCode("O'Brien")).toBeNull();
    expect(nameCode("ada@example.test")).toBe("name_looks_like_email");
    expect(nameCode("Ada2")).toBe("name_invalid");
    expect(nameCode(".Ada")).toBe("name_invalid");
  });

  it("checks email, phone, birth date, and postal code", () => {
    expect(emailCode(" Ada@Example.TEST ")).toBeNull();
    expect(emailCode("Ada Example")).toBe("email_invalid");
    expect(phoneCode("+352 621 000 000")).toBeNull();
    expect(phoneCode("12345")).toBe("phone_invalid");
    expect(dobCode("1899-12-31")).toBe("dob_invalid");
    expect(dobCode("1971-10-02")).toBeNull();
    expect(postalProblem("1234", "LU")).toBeNull();
    expect(postalProblem("12345", "LU")).toBe("postal_code_invalid");
    expect(postalProblem("ABC", "US")).toBeNull();
  });
});