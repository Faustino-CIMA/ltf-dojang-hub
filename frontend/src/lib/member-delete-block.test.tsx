import { render, screen } from "@testing-library/react";

import de from "@/messages/de.json";
import en from "@/messages/en.json";
import fr from "@/messages/fr.json";
import lb from "@/messages/lb.json";
import { formatFullName } from "@/lib/person-name";
import {
  memberDeleteBlockedNotice,
  memberDeleteBlockedSentence,
  type MemberDeleteBlocks,
} from "@/lib/member-delete-block";

const blocks: MemberDeleteBlocks = {
  licenses: 0,
  invoices: 1,
  orders: 1,
  payments: 1,
  credit_notes: 0,
  refunds: 0,
  transfers: 0,
  print_jobs: 0,
  grade_history: 0,
};

type Catalog = { ClubAdmin: Record<string, string> };

function catalogTranslator(catalog: Catalog) {
  return (key: string, values: { count: number } | { items: string }) => {
    const template = catalog.ClubAdmin[key];
    if ("count" in values) {
      const match = template.match(/\{count, plural, one \{([^}]*)\} other \{([^}]*)\}\}/);
      const chosen = values.count === 1 ? match?.[1] ?? "" : match?.[2] ?? "";
      return chosen.replaceAll("#", String(values.count));
    }
    return template.replaceAll("{items}", values.items);
  };
}

function sentence(catalog: Catalog) {
  return memberDeleteBlockedSentence(catalogTranslator(catalog), blocks);
}

test("the member list sentence uses the counts and leaves out zeros", () => {
  expect(sentence(en)).toBe("This member cannot be deleted yet. Still on file: 1 invoice, 1 order, 1 payment.");
  expect(sentence(fr)).toBe(
    "Ce membre ne peut pas encore être supprimé. Encore au dossier : 1 facture, 1 commande, 1 paiement.",
  );
  expect(sentence(de)).toBe(
    "Dieses Mitglied kann noch nicht gelöscht werden. Noch gespeichert: 1 Rechnung, 1 Auftrag, 1 Zahlung.",
  );
  expect(sentence(lb)).toBe(
    "Dëse Member kann nach net geläscht ginn. Nach am Dossier: 1 Rechnung, 1 Bestellung, 1 Bezuelung.",
  );
});

test("the French member list notice puts the last name first", () => {
  const notice = memberDeleteBlockedNotice(
    formatFullName({ first_name: "Max", last_name: "Keller" }),
    sentence(fr),
  );
  render(<p>{notice}</p>);
  expect(
    screen.getByText(
      "KELLER Max. Ce membre ne peut pas encore être supprimé. Encore au dossier : 1 facture, 1 commande, 1 paiement.",
    ),
  ).toBeInTheDocument();
});
