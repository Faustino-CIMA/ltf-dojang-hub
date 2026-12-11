const LAW = {
  en: "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679",
  fr: "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32016R0679",
  de: "https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:32016R0679",
} as const;

export function publicationLawLinks(locale: string): { href: string; labelKey: "publicationLawLink" | "publicationLawLinkFr" | "publicationLawLinkDe" }[] {
  if (locale === "lb") {
    return [
      { href: LAW.fr, labelKey: "publicationLawLinkFr" },
      { href: LAW.de, labelKey: "publicationLawLinkDe" },
    ];
  }
  const code = locale === "fr" || locale === "de" ? locale : "en";
  return [{ href: LAW[code], labelKey: "publicationLawLink" }];
}
