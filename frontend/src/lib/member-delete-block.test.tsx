import { render, screen } from "@testing-library/react";

import de from "@/messages/de.json";
import en from "@/messages/en.json";
import fr from "@/messages/fr.json";
import lb from "@/messages/lb.json";
import { formatFullName } from "@/lib/person-name";
import {
  deleteBatchSummary,
  memberDeleteBlockedNotice,
  memberDeleteBlockedSentence,
  memberDeleteFailureReason,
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
  return (key: string, values: Record<string, string | number>) => {
    const template = catalog.ClubAdmin[key] ?? key;
    if ("count" in values) {
      const match = template.match(/\{count, plural, one \{([^}]*)\} other \{([^}]*)\}\}/);
      const chosen = values.count === 1 ? match?.[1] ?? "" : match?.[2] ?? "";
      return chosen.replaceAll("#", String(values.count));
    }
    return Object.entries(values).reduce(
      (text, [name, value]) => text.replaceAll(`{${name}}`, String(value)),
      template,
    );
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

test("a blocked delete names the invoice and keeps a mixed batch selection", () => {
  const detailed: MemberDeleteBlocks = {
    ...blocks,
    payments: 0,
    open_invoices: [{ id: 2, number: "INV-2026-0002", outstanding: "200.00", currency: "EUR" }],
  };
  expect(sentenceWith(en, detailed)).toBe(
    "This member cannot be deleted yet. Still on file: INV-2026-0002, 200.00 EUR still due. Pay, void, or credit the invoice.",
  );
  expect(memberDeleteFailureReason(new Error("Server error (500). Please try again."), catalogTranslator(en))).toBe(
    "Server error (500). Please try again.",
  );
  expect(
    deleteBatchSummary([
      { id: 1, deleted: true },
      { id: 2, deleted: false },
    ]),
  ).toEqual({ deleted: 1, failed: 1, failedIds: [2] });
});

function sentenceWith(catalog: Catalog, detailed: MemberDeleteBlocks) {
  return memberDeleteBlockedSentence(catalogTranslator(catalog), detailed);
}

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
