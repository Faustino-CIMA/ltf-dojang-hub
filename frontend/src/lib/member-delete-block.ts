export type MemberDeleteBlocks = {
  licenses: number;
  invoices: number;
  orders: number;
  payments: number;
  credit_notes: number;
  refunds: number;
  transfers: number;
  print_jobs: number;
  grade_history: number;
};

const BLOCK_LINES: Array<[keyof MemberDeleteBlocks, string]> = [
  ["invoices", "memberDeleteBlockedInvoice"],
  ["orders", "memberDeleteBlockedOrder"],
  ["payments", "memberDeleteBlockedPayment"],
  ["credit_notes", "memberDeleteBlockedCreditNote"],
  ["refunds", "memberDeleteBlockedRefund"],
  ["licenses", "memberDeleteBlockedLicence"],
  ["transfers", "memberDeleteBlockedTransfer"],
  ["print_jobs", "memberDeleteBlockedPrintJob"],
  ["grade_history", "memberDeleteBlockedGrade"],
];

type CountTranslator = (key: string, values: { count: number } | { items: string }) => string;

export function readMemberDeleteBlocks(error: unknown): MemberDeleteBlocks | null {
  if (!error || typeof error !== "object" || !("body" in error)) {
    return null;
  }
  const body = (error as { body?: { code?: string; blocks?: Partial<MemberDeleteBlocks> } }).body;
  if (!body || body.code !== "member_delete_blocked" || !body.blocks) {
    return null;
  }
  return {
    licenses: Number(body.blocks.licenses ?? 0),
    invoices: Number(body.blocks.invoices ?? 0),
    orders: Number(body.blocks.orders ?? 0),
    payments: Number(body.blocks.payments ?? 0),
    credit_notes: Number(body.blocks.credit_notes ?? 0),
    refunds: Number(body.blocks.refunds ?? 0),
    transfers: Number(body.blocks.transfers ?? 0),
    print_jobs: Number(body.blocks.print_jobs ?? 0),
    grade_history: Number(body.blocks.grade_history ?? 0),
  };
}

export function memberDeleteBlockedSentence(translate: CountTranslator, blocks: MemberDeleteBlocks): string {
  const items = BLOCK_LINES.flatMap(([key, messageKey]) => {
    const count = blocks[key] ?? 0;
    return count > 0 ? [translate(messageKey, { count })] : [];
  });
  if (items.length === 0) {
    return translate("memberDeleteBlockedEmpty", { items: "" });
  }
  return translate("memberDeleteBlocked", { items: items.join(", ") });
}

export function memberDeleteBlockedNotice(name: string, sentence: string): string {
  const cleaned = name.trim();
  return cleaned ? `${cleaned}. ${sentence}` : sentence;
}
