import de from "../../messages/de.json";
import en from "../../messages/en.json";
import fr from "../../messages/fr.json";
import lb from "../../messages/lb.json";

const catalogs = { en, fr, de, lb };

describe("required field copy", () => {
  it("shares the legend and the phone line in all four catalogs", () => {
    expect(en.Join.requiredLegend).toBe("Fields marked with * are required.");
    expect(fr.Join.requiredLegend).toBe("Les champs marqués d'un * sont obligatoires.");
    expect(de.Join.requiredLegend).toBe("Felder mit * sind Pflichtfelder.");
    expect(lb.Join.requiredLegend).toBe("Felder mat * sinn obligatoresch.");
    expect(en.Join.phoneEither).toBe("At least one phone is required.");
    expect(fr.Join.phoneEither).toBe("Au moins un téléphone est obligatoire.");
    expect(de.Join.phoneEither).toBe("Mindestens ein Telefon ist ein Pflichtfeld.");
    expect(lb.Join.phoneEither).toBe("Op d'mannst een Telefon ass obligatoresch.");
    for (const catalog of Object.values(catalogs)) {
      expect(catalog.Join.requiredLegend).toBeTruthy();
      expect(catalog.Join.phoneEither).toBeTruthy();
      expect(JSON.stringify(catalog)).not.toContain("Every field on this form is required.");
    }
  });
});
