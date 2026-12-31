import { apiRequest } from "./api";
import { publishDeskRefresh } from "./desk-live-refresh";

export type LicenseCancellationLine = {
  id: number;
  license_id: number;
  order_item_id: number;
  amount: string;
  status: string;
  member_name: string;
  license_label: string;
  license_status: string;
};

export type LicenseCancellationRequest = {
  id: number;
  status: string;
  reason: string;
  decline_reason: string;
  requester_desk: string;
  requester_name: string;
  club_id: number;
  club_name: string;
  invoice_id: number;
  invoice_number: string;
  invoice_status: string;
  currency: string;
  credit_note_id: number | null;
  credit_number: string;
  created_at: string;
  resolved_at: string | null;
  resolved_by_name: string;
  total: string;
  lines: LicenseCancellationLine[];
};

export type LicenseCancellationCounts = {
  pending: number;
  approved: number;
  declined: number;
  all: number;
};

export type LicenseCancellationPreviewGroup = {
  invoice_id: number;
  invoice_number: string;
  invoice_status: string;
  club_id: number;
  club_name: string;
  currency: string;
  total: string;
  lines: Array<{
    license_id: number;
    order_item_id: number;
    member_name: string;
    license_label: string;
    amount: string;
  }>;
};

export type LicenseCancellationPreview = {
  requester_desk: string;
  can_approve_now: boolean;
  groups: LicenseCancellationPreviewGroup[];
};

export function previewLicenseCancellation(licenseIds: number[]) {
  return apiRequest<LicenseCancellationPreview>("/api/license-cancellations/preview/", {
    method: "POST",
    body: JSON.stringify({ license_ids: licenseIds }),
  });
}

export function createLicenseCancellation(input: {
  licenseIds: number[];
  reason: string;
  approveNow?: boolean;
}) {
  return apiRequest<{ requests: LicenseCancellationRequest[] }>("/api/license-cancellations/", {
    method: "POST",
    body: JSON.stringify({
      license_ids: input.licenseIds,
      reason: input.reason,
      approve_now: Boolean(input.approveNow),
    }),
  }).then((payload) => {
    publishDeskRefresh();
    return payload;
  });
}

export function getLicenseCancellations(status = "pending") {
  const search = new URLSearchParams();
  if (status) {
    search.set("status", status);
  }
  const suffix = search.toString();
  return apiRequest<LicenseCancellationRequest[]>(
    `/api/license-cancellations/${suffix ? `?${suffix}` : ""}`,
  );
}

export function getLicenseCancellationCounts() {
  return apiRequest<LicenseCancellationCounts>("/api/license-cancellations/counts/");
}

export function getLicenseCancellation(id: number) {
  return apiRequest<LicenseCancellationRequest>(`/api/license-cancellations/${id}/`);
}

export function approveLicenseCancellation(id: number, lineIds?: number[]) {
  return apiRequest<LicenseCancellationRequest>(`/api/license-cancellations/${id}/approve/`, {
    method: "POST",
    body: JSON.stringify(lineIds ? { line_ids: lineIds } : {}),
  }).then((payload) => {
    publishDeskRefresh();
    return payload;
  });
}

export function declineLicenseCancellation(id: number, reason: string) {
  return apiRequest<LicenseCancellationRequest>(`/api/license-cancellations/${id}/decline/`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  }).then((payload) => {
    publishDeskRefresh();
    return payload;
  });
}
