export type MemberDeleteInvoice = {
  id: number;
  number: string;
  outstanding: string;
  currency: string;
};

export type MemberDeleteTransfer = {
  id: number;
  from_club?: string;
  to_club?: string;
};

export type MemberDeletePrintLine = {
  id: number;
  job_number: string;
};

export type MemberDeleteOrderLine = {
  id: number;
  order_number: string;
  description: string;
};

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
  open_invoices?: MemberDeleteInvoice[];
  pending_transfers?: MemberDeleteTransfer[];
  print_lines?: MemberDeletePrintLine[];
  order_lines?: MemberDeleteOrderLine[];
};

export type DeleteBlockPiece =
  | { kind: "text"; text: string }
  | { kind: "invoice"; id: number; text: string }
  | { kind: "hint"; text: string };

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

type BlockTranslator = (key: string, values: Record<string, string | number>) => string;

function asList<T>(value: unknown): T[] {
  return Array.isArray(value) ? (value as T[]) : [];
}

export function readMemberDeleteBlocks(error: unknown): MemberDeleteBlocks | null {
  if (!error || typeof error !== "object" || !("body" in error)) {
    return null;
  }
  const body = (error as { body?: { code?: string; blocks?: Partial<MemberDeleteBlocks> } }).body;
  if (!body || body.code !== "member_delete_blocked" || !body.blocks) {
    return null;
  }
  const blocks = body.blocks;
  return {
    licenses: Number(blocks.licenses ?? 0),
    invoices: Number(blocks.invoices ?? 0),
    orders: Number(blocks.orders ?? 0),
    payments: Number(blocks.payments ?? 0),
    credit_notes: Number(blocks.credit_notes ?? 0),
    refunds: Number(blocks.refunds ?? 0),
    transfers: Number(blocks.transfers ?? 0),
    print_jobs: Number(blocks.print_jobs ?? 0),
    grade_history: Number(blocks.grade_history ?? 0),
    open_invoices: asList<MemberDeleteInvoice>(blocks.open_invoices),
    pending_transfers: asList<MemberDeleteTransfer>(blocks.pending_transfers),
    print_lines: asList<MemberDeletePrintLine>(blocks.print_lines),
    order_lines: asList<MemberDeleteOrderLine>(blocks.order_lines),
  };
}

export function memberDeleteBlockPieces(translate: BlockTranslator, blocks: MemberDeleteBlocks): DeleteBlockPiece[] {
  const pieces: DeleteBlockPiece[] = [];
  const invoices = blocks.open_invoices ?? [];
  const namedInvoices = invoices.length > 0;
  if (namedInvoices) {
    for (const invoice of invoices) {
      const text = invoice.number
        ? translate("memberDeleteBlockedInvoiceItem", {
            number: invoice.number,
            amount: invoice.outstanding,
            currency: invoice.currency,
          })
        : translate("memberDeleteBlockedInvoiceDraft", {
            amount: invoice.outstanding,
            currency: invoice.currency,
          });
      pieces.push({ kind: "invoice", id: invoice.id, text });
    }
  }
  for (const [key, messageKey] of BLOCK_LINES) {
    if (namedInvoices && ["invoices", "orders", "payments", "credit_notes", "refunds"].includes(key)) {
      continue;
    }
    if ((blocks.pending_transfers ?? []).length > 0 && key === "transfers") {
      continue;
    }
    if ((blocks.print_lines ?? []).length > 0 && key === "print_jobs") {
      continue;
    }
    const count = Number(blocks[key] ?? 0);
    if (count > 0) {
      pieces.push({ kind: "text", text: translate(messageKey, { count }) });
    }
  }
  if ((blocks.pending_transfers ?? []).length > 0) {
    pieces.push({ kind: "text", text: translate("memberDeleteBlockedTransferOpen", {}) });
  }
  for (const line of blocks.print_lines ?? []) {
    pieces.push({
      kind: "text",
      text: translate("memberDeleteBlockedPrintItem", { job: line.job_number }),
    });
  }
  for (const line of blocks.order_lines ?? []) {
    pieces.push({
      kind: "text",
      text: translate("memberDeleteBlockedOrderLine", { number: line.order_number }),
    });
  }
  if (namedInvoices) {
    pieces.push({ kind: "hint", text: translate("memberDeleteBlockedInvoiceHint", {}) });
  }
  return pieces;
}

export function memberDeleteBlockedSentence(translate: BlockTranslator, blocks: MemberDeleteBlocks): string {
  const pieces = memberDeleteBlockPieces(translate, blocks);
  const items = pieces.filter((piece) => piece.kind !== "hint").map((piece) => piece.text);
  const hint = pieces.find((piece) => piece.kind === "hint")?.text ?? "";
  if (items.length === 0) {
    return translate("memberDeleteBlockedEmpty", { items: "" });
  }
  const sentence = translate("memberDeleteBlocked", { items: items.join(", ") });
  return hint ? `${sentence} ${hint}` : sentence;
}

export function memberDeleteFailureReason(error: unknown, translate: BlockTranslator): string {
  const blocks = readMemberDeleteBlocks(error);
  if (blocks) {
    return memberDeleteBlockedSentence(translate, blocks);
  }
  if (error instanceof Error && error.message.trim()) {
    return error.message.trim();
  }
  return "";
}

export function memberDeleteBlockedNotice(name: string, sentence: string): string {
  const cleaned = name.trim();
  return cleaned ? `${cleaned}. ${sentence}` : sentence;
}

export function deleteBatchSummary(lines: Array<{ id: number; deleted: boolean }>): {
  deleted: number;
  failed: number;
  failedIds: number[];
} {
  const failedIds = lines.filter((line) => !line.deleted).map((line) => line.id);
  return { deleted: lines.length - failedIds.length, failed: failedIds.length, failedIds };
}
