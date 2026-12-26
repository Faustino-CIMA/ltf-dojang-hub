export type OverviewSeverity = "info" | "warning" | "critical";

export function ltfAdminItemSeverity(id: string, severity?: OverviewSeverity | null): OverviewSeverity {
  if (id === "expiring") {
    return "warning";
  }
  if (severity === "critical" || severity === "warning" || severity === "info") {
    return severity;
  }
  return "info";
}

export function clubAttentionSeverity(id: string): OverviewSeverity {
  if (id === "no-licence") {
    return "critical";
  }
  if (id === "expiring" || id === "overdue" || id === "transfers") {
    return "warning";
  }
  return "info";
}

export function financeQueueLabelKey(key: string) {
  switch (key) {
    case "issued_invoices_overdue_7d":
      return "overviewActionIssuedInvoicesOverdue7d";
    case "receivables_90_plus":
      return "overviewActionReceivables90Plus";
    case "license_types_without_active_price":
      return "overviewActionMissingActivePrice";
    case "paid_orders_with_pending_licenses":
      return "overviewActionPaidOrdersPendingLicenses";
    case "failed_or_cancelled_payments_30d":
      return "overviewActionFailedOrCancelledPayments30d";
    case "license_cancellation_requests":
      return "overviewActionLicenseCancellations";
    case "license_cancellation":
      return "noticeLicenseCancellation";
    default:
      return "";
  }
}
