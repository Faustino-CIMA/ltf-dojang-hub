import { API_URL, apiRequest } from "./api";
import { readActiveDeskHeader } from "./active-desk";
import { getToken } from "./auth";
import { PaginatedResponse } from "./pagination";

export type CreditNoteRefundStatus = "no_refund_due" | "refund_due" | "partly_refunded" | "refunded";

export type CreditNoteListRow = {
  id: number;
  credit_number: string;
  created_at: string;
  club_id: number;
  club_name: string;
  invoice_id: number;
  invoice_number: string;
  members_summary: string;
  amount: string;
  currency: string;
  reason: string;
  refund_status: CreditNoteRefundStatus;
  refunded_amount: string;
  has_pdf: boolean;
  cancellation_request_id: number | null;
};

export type CreditNoteListParams = {
  page: number;
  pageSize: number;
  q?: string;
  refundStatus?: string;
  dateFrom?: string;
  dateTo?: string;
  clubId?: number;
  id?: number;
};

function creditNoteQuery(params: CreditNoteListParams, desk: "finance" | "club") {
  const search = new URLSearchParams();
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  if (params.q) {
    search.set("q", params.q);
  }
  if (params.refundStatus) {
    search.set("refund_status", params.refundStatus);
  }
  if (params.dateFrom) {
    search.set("date_from", params.dateFrom);
  }
  if (params.dateTo) {
    search.set("date_to", params.dateTo);
  }
  if (desk === "finance" && params.clubId) {
    search.set("club_id", String(params.clubId));
  }
  if (params.id) {
    search.set("id", String(params.id));
  }
  return search;
}

function creditNotePath(desk: "finance" | "club") {
  return desk === "club" ? "/api/club-credit-notes/" : "/api/credit-notes/";
}

export function getCreditNotesPage(desk: "finance" | "club", params: CreditNoteListParams) {
  const search = creditNoteQuery(params, desk);
  return apiRequest<PaginatedResponse<CreditNoteListRow>>(`${creditNotePath(desk)}?${search.toString()}`);
}

export async function downloadCreditNotesCsv(desk: "finance" | "club", params: Omit<CreditNoteListParams, "page" | "pageSize">) {
  const search = creditNoteQuery({ ...params, page: 1, pageSize: 50 }, desk);
  search.delete("page");
  search.delete("page_size");
  search.set("export", "csv");
  const token = getToken();
  const deskHeader = readActiveDeskHeader();
  const response = await fetch(`${API_URL}${creditNotePath(desk)}?${search.toString()}`, {
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...(deskHeader ? { "X-Desk": deskHeader } : {}),
    },
  });
  if (!response.ok) {
    throw new Error("credit_notes_csv_failed");
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "credit-notes.csv";
  link.click();
  URL.revokeObjectURL(url);
}
