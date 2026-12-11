import de from "../../messages/de.json";
import en from "../../messages/en.json";
import fr from "../../messages/fr.json";
import lb from "../../messages/lb.json";

import { publicationLawLinks } from "./publication-law";

const KEYS = [
  "publicationSummary",
  "publicationSummaryChild",
  "publicationAgree",
  "publicationDecline",
  "publicationMore",
  "publicationDetails",
  "publicationLawLink",
  "publicationLawLinkFr",
  "publicationLawLinkDe",
  "publication_required",
] as const;

describe("photo consent copy", () => {
  it("shares the new keys in en, fr, de, and lb", () => {
    for (const catalog of [en, fr, de, lb]) {
      for (const key of KEYS) {
        expect(catalog.Join[key].trim().length).toBeGreaterThan(0);
        expect(catalog.Join[key]).not.toMatch(/Article 8|pending legal review/i);
      }
    }
    expect(en.Join.publicationSummary).toMatch(/not a condition of joining/i);
    expect(en.Join.publicationSummaryChild).toMatch(/legal guardian/i);
    expect(en.Join.publicationDetails).toMatch(/cnpd\.public\.lu/);
  });

  it("points each language at the official GDPR text", () => {
    expect(publicationLawLinks("en")).toEqual([
      { href: "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679", labelKey: "publicationLawLink" },
    ]);
    expect(publicationLawLinks("fr")[0].href).toContain("/FR/TXT/");
    expect(publicationLawLinks("de")[0].href).toContain("/DE/TXT/");
    expect(publicationLawLinks("lb").map((link) => link.href)).toEqual([
      "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32016R0679",
      "https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32016R0679",
    ]);
  });
});
