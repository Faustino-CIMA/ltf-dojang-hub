import { API_URL, apiRequest } from "./api";
import { getToken } from "./auth";
import { formatFullName } from "./person-name";
import { PaginatedResponse, unwrapListResponse } from "./pagination";
import type { StuckLicenseReason } from "./stuck-license-reason";

type ApiCallOptions = {
  signal?: AbortSignal;
};

export type FinanceOrderItem = {
  id: number;
  license: FinanceLicense | null;
  fee_type?: number | null;
  description?: string;
  billing_year?: number | null;
  price_snapshot: string;
  quantity: number;
  charged_amount?: string | null;
  module_purchase?: boolean;
  member_id?: number | null;
  member_first_name?: string | null;
  member_last_name?: string | null;
  member_ltf_licenseid?: string | null;
  credited?: boolean;
  credit_number?: string;
};

export function orderItemMemberDisplay(
  item: FinanceOrderItem,
  membersById?: Record<number, { first_name: string; last_name: string; ltf_licenseid?: string }>,
  unknownLabel = "Unknown member"
): { name: string; ltfLicenseId: string } {
  const fromItem = formatFullName({
    first_name: item.member_first_name,
    last_name: item.member_last_name,
  });
  if (fromItem) {
    return {
      name: fromItem,
      ltfLicenseId: (item.member_ltf_licenseid ?? "").trim() || "-",
    };
  }
  const memberId = item.member_id ?? item.license?.member ?? null;
  const member = memberId != null ? membersById?.[memberId] : undefined;
  if (member) {
    const name = formatFullName(member);
    return {
      name: name || unknownLabel,
      ltfLicenseId: (member.ltf_licenseid ?? "").trim() || "-",
    };
  }
  const description = (item.description ?? "").trim();
  if (description) {
    return { name: description, ltfLicenseId: "-" };
  }
  return { name: unknownLabel, ltfLicenseId: "-" };
}

export function orderItemYearLabel(item: FinanceOrderItem): string {
  if (item.license?.year != null) {
    return String(item.license.year);
  }
  if (item.billing_year != null) {
    return String(item.billing_year);
  }
  return "—";
}

export function orderItemLabel(item: FinanceOrderItem): string {
  const description = (item.description ?? "").trim();
  const year = item.billing_year ?? item.license?.year ?? null;
  if (description) {
    if (year != null && !description.includes(String(year))) {
      return `${description} ${year}`;
    }
    return description;
  }
  if (year != null) {
    return String(year);
  }
  return "—";
}

export function isClubFeeItem(item: FinanceOrderItem): boolean {
  return !item.license;
}

export function orderItemsAreClubFees(items: FinanceOrderItem[] | undefined): boolean {
  return Boolean(items?.length) && items!.every((item) => isClubFeeItem(item));
}

export function orderItemsAreModulePurchases(items: FinanceOrderItem[] | undefined): boolean {
  return Boolean(items?.length) && items!.every((item) => item.module_purchase === true);
}

export function modulePurchaseUnitPrice(item: FinanceOrderItem, currency: string): string {
  return `${item.price_snapshot} ${currency}`.trim();
}

export function modulePurchaseLineTotal(item: FinanceOrderItem, currency: string): string {
  const amount = item.charged_amount || item.price_snapshot;
  return `${amount} ${currency}`.trim();
}

export type FinanceLedger = "federation" | "club";

export function isClubLedger(row: { ledger?: string | null }): boolean {
  return row.ledger === "club";
}

export type Club = {
  id: number;
  name: string;
  city: string;
  address: string;
  created_by: number;
  admins: number[];
  created_at: string;
  updated_at: string;
};

export type Member = {
  id: number;
  user: number | null;
  club: number;
  first_name: string;
  last_name: string;
  sex: "M" | "F";
  email: string;
  wt_licenseid: string;
  ltf_licenseid: string;
  date_of_birth: string | null;
  belt_rank: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type FinanceLicense = {
  id: number;
  member: number;
  club: number;
  license_type: number;
  year: number;
  status: string;
  display_status?: string | null;
  scheduled_activation_date?: string | null;
  issued_at: string | null;
  created_at: string;
  updated_at: string;
};

export type FinanceInvoice = {
  id: number;
  invoice_number: string;
  order: number | null;
  club: number;
  club_name?: string;
  member: number | null;
  ledger?: FinanceLedger;
  status: string;
  currency: string;
  subtotal: string;
  tax_total: string;
  total: string;
  credited_total?: string;
  paid_total?: string;
  outstanding?: string;
  refunded_total?: string;
  refund_due?: string;
  credit_note_count?: number;
  refunds?: Array<{
    id: number;
    amount: string;
    currency: string;
    method: string;
    refunded_on: string;
    reference: string;
    status: string;
  }>;
  credit_notes?: Array<{
    id: number;
    credit_number: string;
    amount: string;
    reason: string;
    created_at: string;
    has_pdf?: boolean;
    cancellation_request_id?: number | null;
    lines?: Array<{
      id: number;
      order_item: number;
      license: number | null;
      amount: string;
      member_name_snapshot: string;
      license_label_snapshot: string;
    }>;
  }>;
  last_reminded_at?: string | null;
  payment_methods?: Array<{
    id: number;
    kind: string;
    name: string;
    lines: string[];
    link: string;
    reference: string;
  }>;
  stripe_invoice_id?: string | null;
  stripe_customer_id?: string | null;
  issued_at: string | null;
  paid_at: string | null;
  item_quantity?: number;
  categories?: string[];
  created_at: string;
  updated_at: string;
};

export type FinanceOrder = {
  id: number;
  order_number: string;
  club: number;
  club_name?: string;
  member: number | null;
  ledger?: FinanceLedger;
  status: string;
  currency: string;
  subtotal: string;
  tax_total: string;
  total: string;
  stripe_payment_intent_id?: string | null;
  stripe_checkout_session_id?: string | null;
  item_quantity?: number;
  categories?: string[];
  created_at: string;
  updated_at: string;
  items?: FinanceOrderItem[];
  invoice?: FinanceInvoice | null;
  stuck_license_reasons?: StuckLicenseReason[];
};

export type FinanceAuditLogMetadataRow = {
  key: string;
  label: string;
  value: string;
};

export type FinanceAuditLog = {
  id: number;
  action: string;
  message: string;
  metadata: Record<string, unknown> | null;
  metadata_display?: FinanceAuditLogMetadataRow[];
  actor: number | null;
  actor_name?: string | null;
  club: number | null;
  club_name?: string | null;
  member: number | null;
  member_name?: string | null;
  member_ltf_licenseid?: string | null;
  license: number | null;
  license_label?: string | null;
  order: number | null;
  order_number?: string | null;
  invoice: number | null;
  invoice_number?: string | null;
  created_at: string;
};

export type Payment = {
  id: number;
  invoice: number;
  invoice_number?: string;
  order: number;
  order_number?: string;
  club?: number;
  club_name?: string;
  ledger?: FinanceLedger;
  amount: string;
  currency: string;
  method: string;
  provider: string;
  status: string;
  reference: string;
  notes: string;
  payconiq_payment_id: string | null;
  payconiq_payment_url: string | null;
  payconiq_status: string | null;
  card_brand: string;
  card_last4: string;
  card_exp_month: number | null;
  card_exp_year: number | null;
  paid_at: string | null;
  created_by: number | null;
  created_at: string;
};

export type LicensePrice = {
  id: number;
  license_type: number;
  license_type_name?: string;
  amount: string;
  currency: string;
  effective_from: string;
  created_by: number | null;
  created_at: string;
};

export type LicenseTypePolicy = {
  id: number;
  license_type: number;
  allow_current_year_order: boolean;
  current_start_month: number;
  current_start_day: number;
  current_end_month: number;
  current_end_day: number;
  allow_next_year_preorder: boolean;
  next_start_month: number;
  next_start_day: number;
  next_end_month: number;
  next_end_day: number;
  validity_mode?: "calendar_year" | "duration";
  duration_years?: number;
  duration_days?: number;
  reminders_enabled?: boolean;
  reminder_offsets?: number[];
  created_at: string;
  updated_at: string;
};

export type LicenseTypePolicyInput = {
  allow_current_year_order: boolean;
  current_start_month: number;
  current_start_day: number;
  current_end_month: number;
  current_end_day: number;
  allow_next_year_preorder: boolean;
  next_start_month: number;
  next_start_day: number;
  next_end_month: number;
  next_end_day: number;
  validity_mode: "calendar_year" | "duration";
  duration_years: number;
  duration_days: number;
  reminders_enabled: boolean;
  reminder_offsets: number[];
};

export type ClubFeeCadence = "one_off" | "annual" | "per_member" | "per_event";
export type ModuleFeePricingType = "flat" | "per_active_member";

export type ClubFeeType = {
  id: number;
  name: string;
  code: string;
  description: string;
  cadence: ClubFeeCadence;
  year: number | null;
  module_id?: string | null;
  is_active: boolean;
  has_invoices?: boolean;
  current_amount: string | null;
  current_currency: string | null;
  current_pricing_type?: ModuleFeePricingType | null;
  current_minimum_amount?: string | null;
  current_maximum_amount?: string | null;
  current_effective_from?: string | null;
  created_at: string;
  updated_at: string;
};

export type ClubFeePrice = {
  id: number;
  fee_type: number;
  amount: string;
  pricing_type?: ModuleFeePricingType;
  minimum_amount?: string | null;
  maximum_amount?: string | null;
  currency: string;
  effective_from: string;
  created_by: number | null;
  created_at: string;
};

export type ClubModuleFeeRow = {
  module_id: string;
  name: string;
  enabled: boolean;
  switched_off?: boolean;
  switched_off_reason?: string;
  switched_off_at?: string | null;
  has_price: boolean;
  pricing_type: ModuleFeePricingType | null;
  amount: string | null;
  currency: string;
  minimum_amount: string | null;
  maximum_amount?: string | null;
  effective_from: string | null;
  active_member_count: number;
  calculated_amount: string | null;
  estimated_amount: string | null;
  minimum_applied: boolean;
  maximum_applied?: boolean;
};

export type ClubModuleFeeQuote = {
  club_id: number;
  year: number;
  active_member_count: number;
  estimate: boolean;
  modules: ClubModuleFeeRow[];
};

export type FinanceLicenseType = {
  id: number;
  name: string;
  code: string;
  exclusivity_group?: string;
  in_use?: boolean;
  created_at: string;
  updated_at: string;
  policy?: LicenseTypePolicy;
};

export type OverviewLink = {
  label_key: string;
  path: string;
};

export type LtfFinanceOverviewResponse = {
  meta: {
    version: "1.0";
    role: "ltf_finance";
    generated_at: string;
    period: {
      today: string;
      month_start: string;
      month_end: string;
      expiring_window_days: number;
    };
  };
  currency: string;
  cards: {
    received_orders: number;
    delivered_orders: number;
    cancelled_orders: number;
    issued_invoices_open: number;
    paid_invoices: number;
    outstanding_amount: string;
    collected_this_month_amount: string;
    other_income_this_year: string;
    pricing_coverage: {
      total_license_types: number;
      with_active_price: number;
      missing_active_price: number;
    };
  };
  scheduled_licenses?: {
    count: number;
    by_year: Array<{ year: number; count: number }>;
    path: string;
  };
  action_queue: Array<{
    key:
      | "issued_invoices_overdue_7d"
      | "receivables_90_plus"
      | "license_types_without_active_price"
      | "paid_orders_with_pending_licenses"
      | "failed_or_cancelled_payments_30d";
    count: number;
    severity: "info" | "warning" | "critical";
    link: OverviewLink;
  }>;
  distributions: {
    orders_by_status: {
      draft: number;
      pending: number;
      paid: number;
      cancelled: number;
      refunded: number;
    };
    invoices_by_status: {
      draft: number;
      issued: number;
      paid: number;
      void: number;
    };
  };
  recent_activity: Array<{
    id: number;
    created_at: string;
    action: string;
    message: string;
    club_id: number | null;
    club_name: string | null;
    order_id: number | null;
    order_number: string | null;
    invoice_id: number | null;
    invoice_number: string | null;
  }>;
  links: {
    orders: OverviewLink;
    invoices: OverviewLink;
    payments: OverviewLink;
    license_settings: OverviewLink;
    audit_log: OverviewLink;
  };
};

export type { PaginatedResponse } from "./pagination";

type FinanceOrderQueryParams = {
  q?: string;
  status?: string;
  clubId?: number;
  issue?: string;
};

type FinanceOrderPageParams = FinanceOrderQueryParams & {
  page: number;
  pageSize: number;
};

function buildFinanceOrderQuery(params?: FinanceOrderQueryParams) {
  const search = new URLSearchParams();
  if (params?.q) {
    search.set("q", params.q);
  }
  if (params?.status) {
    search.set("status", params.status);
  }
  if (params?.clubId) {
    search.set("club_id", String(params.clubId));
  }
  if (params?.issue) {
    search.set("issue", params.issue);
  }
  return search;
}

export function getFinanceOrders(options?: ApiCallOptions) {
  return getFinanceOrdersList(undefined, options);
}

export function getFinanceOrdersList(
  params?: FinanceOrderQueryParams,
  options?: ApiCallOptions
) {
  const search = buildFinanceOrderQuery(params);
  const suffix = search.toString();
  return apiRequest<FinanceOrder[] | PaginatedResponse<FinanceOrder>>(
    `/api/orders/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  ).then((response) => unwrapListResponse(response));
}

export function getFinanceOrdersPage(
  params: FinanceOrderPageParams,
  options?: ApiCallOptions
) {
  const search = buildFinanceOrderQuery(params);
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  const suffix = search.toString();
  return apiRequest<PaginatedResponse<FinanceOrder>>(
    `/api/orders/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  );
}

export function getFinanceOrder(orderId: number) {
  return apiRequest<FinanceOrder>(`/api/orders/${orderId}/`);
}

export function getFinanceInvoices(options?: ApiCallOptions) {
  return getFinanceInvoicesList(undefined, options);
}

type FinanceInvoiceQueryParams = {
  q?: string;
  status?: string;
  clubId?: number;
  issue?: string;
  credit?: "with_credit_note" | "refund_due";
  ordering?: string;
};

type FinanceInvoicePageParams = FinanceInvoiceQueryParams & {
  page: number;
  pageSize: number;
};

function buildFinanceInvoiceQuery(params?: FinanceInvoiceQueryParams) {
  const search = new URLSearchParams();
  if (params?.q) {
    search.set("q", params.q);
  }
  if (params?.status) {
    search.set("status", params.status);
  }
  if (params?.clubId) {
    search.set("club_id", String(params.clubId));
  }
  if (params?.issue) {
    search.set("issue", params.issue);
  }
  if (params?.credit) {
    search.set("credit", params.credit);
  }
  if (params?.ordering) {
    search.set("ordering", params.ordering);
  }
  return search;
}

export function getFinanceInvoicesList(
  params?: FinanceInvoiceQueryParams,
  options?: ApiCallOptions
) {
  const search = buildFinanceInvoiceQuery(params);
  const suffix = search.toString();
  return apiRequest<FinanceInvoice[] | PaginatedResponse<FinanceInvoice>>(
    `/api/invoices/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  ).then((response) => unwrapListResponse(response));
}

export function getFinanceInvoicesPage(
  params: FinanceInvoicePageParams,
  options?: ApiCallOptions
) {
  const search = buildFinanceInvoiceQuery(params);
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  const suffix = search.toString();
  return apiRequest<PaginatedResponse<FinanceInvoice>>(
    `/api/invoices/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  );
}

export function getFinanceInvoice(invoiceId: number) {
  return apiRequest<FinanceInvoice>(`/api/invoices/${invoiceId}/`);
}

export function createFinanceCreditNote(invoiceId: number, input: { amount: string; reason: string }) {
  return apiRequest<FinanceInvoice>(`/api/invoices/${invoiceId}/credit-note/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function cancelFinanceInvoice(invoiceId: number, input: { reason: string }) {
  return apiRequest<FinanceInvoice>(`/api/invoices/${invoiceId}/cancel/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function recordFinanceRefund(
  invoiceId: number,
  input: { amount: string; method: string; refunded_on: string; reference?: string }
) {
  return apiRequest<FinanceInvoice>(`/api/invoices/${invoiceId}/refunds/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function sendFinanceInvoiceReminder(invoiceId: number) {
  return apiRequest<FinanceInvoice>(`/api/invoices/${invoiceId}/send-reminder/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export type FinanceInvoiceTotals = {
  outstanding_amount: string;
  currency: string;
};

export function getFinanceInvoiceTotals(
  params?: Pick<FinanceInvoiceQueryParams, "q" | "clubId">,
  options?: ApiCallOptions
) {
  const search = new URLSearchParams();
  if (params?.q) {
    search.set("q", params.q);
  }
  if (params?.clubId) {
    search.set("club_id", String(params.clubId));
  }
  const suffix = search.toString();
  return apiRequest<FinanceInvoiceTotals>(`/api/invoices/totals/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

type FinancePaymentQueryParams = {
  invoiceId?: number;
  orderId?: number;
  clubId?: number;
  status?: string;
  q?: string;
  issue?: string;
};

type FinancePaymentPageParams = FinancePaymentQueryParams & {
  page: number;
  pageSize: number;
};

function buildFinancePaymentQuery(params?: FinancePaymentQueryParams) {
  const search = new URLSearchParams();
  if (params?.invoiceId) {
    search.set("invoice_id", String(params.invoiceId));
  }
  if (params?.orderId) {
    search.set("order_id", String(params.orderId));
  }
  if (params?.clubId) {
    search.set("club_id", String(params.clubId));
  }
  if (params?.status) {
    search.set("status", params.status);
  }
  if (params?.q) {
    search.set("q", params.q);
  }
  if (params?.issue) {
    search.set("issue", params.issue);
  }
  return search;
}

export function getFinancePayments(
  params?: FinancePaymentQueryParams,
  options?: ApiCallOptions
) {
  const search = buildFinancePaymentQuery(params);
  const suffix = search.toString();
  return apiRequest<Payment[] | PaginatedResponse<Payment>>(
    `/api/payments/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  ).then((response) => unwrapListResponse(response));
}

export function getFinancePaymentsPage(
  params: FinancePaymentPageParams,
  options?: ApiCallOptions
) {
  const search = buildFinancePaymentQuery(params);
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  const suffix = search.toString();
  return apiRequest<PaginatedResponse<Payment>>(
    `/api/payments/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  );
}

export function getFinanceClubs(options?: ApiCallOptions) {
  return apiRequest<Club[]>("/api/clubs/", {
    signal: options?.signal,
  });
}

export function getFinanceMembers() {
  return apiRequest<Member[]>("/api/members/");
}

export function getFinanceAuditLogs() {
  return getFinanceAuditLogsList();
}

type FinanceAuditLogQueryParams = {
  q?: string;
};

type FinanceAuditLogPageParams = FinanceAuditLogQueryParams & {
  page: number;
  pageSize: number;
};

function buildFinanceAuditLogQuery(params?: FinanceAuditLogQueryParams) {
  const search = new URLSearchParams();
  if (params?.q) {
    search.set("q", params.q);
  }
  return search;
}

export function getFinanceAuditLogsList(
  params?: FinanceAuditLogQueryParams,
  options?: ApiCallOptions
) {
  const search = buildFinanceAuditLogQuery(params);
  const suffix = search.toString();
  return apiRequest<FinanceAuditLog[] | PaginatedResponse<FinanceAuditLog>>(
    `/api/finance-audit-logs/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  ).then((response) => unwrapListResponse(response));
}

export function getFinanceAuditLog(id: number, options?: ApiCallOptions) {
  return apiRequest<FinanceAuditLog>(`/api/finance-audit-logs/${id}/`, {
    signal: options?.signal,
  });
}

export function getFinanceAuditLogsPage(
  params: FinanceAuditLogPageParams,
  options?: ApiCallOptions
) {
  const search = buildFinanceAuditLogQuery(params);
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  const suffix = search.toString();
  return apiRequest<PaginatedResponse<FinanceAuditLog>>(
    `/api/finance-audit-logs/${suffix ? `?${suffix}` : ""}`,
    {
      signal: options?.signal,
    }
  );
}

export function getLtfFinanceOverview(options?: ApiCallOptions) {
  return apiRequest<LtfFinanceOverviewResponse>("/api/dashboard/overview/ltf-finance/", {
    signal: options?.signal,
  });
}

export function getLicensePrices(
  params?: { licenseTypeId?: number },
  options?: ApiCallOptions
) {
  const search = new URLSearchParams();
  if (params?.licenseTypeId) {
    search.set("license_type", String(params.licenseTypeId));
  }
  const suffix = search.toString();
  return apiRequest<LicensePrice[]>(`/api/license-prices/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

export function createLicensePrice(input: {
  license_type: number;
  amount: string;
  currency?: string;
  effective_from?: string;
}) {
  return apiRequest<LicensePrice>("/api/license-prices/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function getFinanceLicenseTypes(options?: ApiCallOptions) {
  return apiRequest<FinanceLicenseType[]>("/api/license-types/", {
    signal: options?.signal,
  });
}

export function createFinanceLicenseType(input: {
  name: string;
  exclusivity_group?: string;
  initial_price_amount?: string;
  initial_price_currency?: string;
  initial_price_effective_from?: string;
  policy?: LicenseTypePolicyInput;
}) {
  return apiRequest<FinanceLicenseType>("/api/license-types/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateFinanceLicenseType(
  id: number,
  input: { name: string; exclusivity_group?: string; policy?: LicenseTypePolicyInput },
) {
  return apiRequest<FinanceLicenseType>(`/api/license-types/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function deleteFinanceLicenseType(id: number) {
  return apiRequest<{ id: number; archived: boolean } | null>(`/api/license-types/${id}/`, {
    method: "DELETE",
  });
}

export function getClubFeeTypes(options?: ApiCallOptions) {
  return apiRequest<ClubFeeType[]>("/api/club-fee-types/", {
    signal: options?.signal,
  });
}

export function createClubFeeType(input: {
  name?: string;
  description?: string;
  cadence?: ClubFeeCadence;
  year?: number | null;
  module_id?: string | null;
  is_active?: boolean;
  initial_amount?: string;
  initial_currency?: string;
  initial_effective_from?: string;
  initial_pricing_type?: ModuleFeePricingType;
  initial_minimum_amount?: string | null;
  initial_maximum_amount?: string | null;
}) {
  return apiRequest<ClubFeeType>("/api/club-fee-types/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateClubFeeType(
  id: number,
  input: {
    name?: string;
    description?: string;
    cadence?: ClubFeeCadence;
    is_active?: boolean;
    initial_amount?: string;
    initial_currency?: string;
    initial_effective_from?: string;
  },
) {
  return apiRequest<ClubFeeType>(`/api/club-fee-types/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export type ModuleBundle = {
  id: number;
  name: string;
  code: string;
  description: string;
  is_active: boolean;
  module_ids: string[];
  current_amount: string | null;
  current_currency: string | null;
  current_effective_from: string | null;
  has_invoices: boolean;
  created_at: string;
  updated_at: string;
};

export type ModuleSubscriptionSettings = {
  subscription_months: number;
  renewal_notice_days: number;
  payment_window_days: number;
  payment_warning_days: number;
  updated_at: string;
};

export function getModuleBundles() {
  return apiRequest<ModuleBundle[]>("/api/module-bundles/");
}

export function createModuleBundle(input: {
  name: string;
  description?: string;
  is_active?: boolean;
  modules: string[];
  initial_amount: string;
  initial_currency?: string;
  initial_effective_from?: string;
}) {
  return apiRequest<ModuleBundle>("/api/module-bundles/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateModuleBundle(
  id: number,
  input: {
    name?: string;
    description?: string;
    is_active?: boolean;
    modules?: string[];
    initial_amount?: string;
    initial_currency?: string;
    initial_effective_from?: string;
  },
) {
  return apiRequest<ModuleBundle>(`/api/module-bundles/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function deleteModuleBundle(id: number) {
  return apiRequest<ModuleBundle | null>(`/api/module-bundles/${id}/`, { method: "DELETE" });
}

export function getModuleSubscriptionSettings() {
  return apiRequest<ModuleSubscriptionSettings>("/api/module-subscription-settings/");
}

export function updateModuleSubscriptionSettings(input: Partial<Omit<ModuleSubscriptionSettings, "updated_at">>) {
  return apiRequest<ModuleSubscriptionSettings>("/api/module-subscription-settings/", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function deleteClubFeeType(id: number) {
  return apiRequest<ClubFeeType | null>(`/api/club-fee-types/${id}/`, {
    method: "DELETE",
  });
}

export function getClubModuleFees(clubId: number) {
  return apiRequest<ClubModuleFeeQuote>(`/api/clubs/${clubId}/module-fees/`);
}

export type ModuleOrderComparisonLine = {
  module_id: string;
  name: string;
  kind: "flat" | "per_member" | "missing";
  amount: string | null;
  unit_amount?: string | null;
  minimum_amount?: string | null;
  maximum_amount?: string | null;
};

export type ModuleOrderOffer = {
  kind: "module" | "bundle";
  key: string;
  module_id: string | null;
  bundle_id: number | null;
  name: string;
  module_ids: string[];
  module_names: string[];
  amount: string | null;
  estimated_amount: string | null;
  currency: string;
  pricing_type: "flat" | "per_active_member" | null;
  minimum_amount?: string | null;
  maximum_amount?: string | null;
  active_member_count: number | null;
  state: "available" | "on" | "open_invoice" | "not_entitled" | "no_price" | "blocked" | "switched_off";
  switched_off?: boolean;
  switched_off_reason?: string;
  switched_off_at?: string | null;
  ends_at: string | null;
  blocked_module_names?: string[];
  invoice_id: number | null;
  invoice_number: string | null;
  comparison: {
    lines: ModuleOrderComparisonLine[];
    sum: string | null;
    difference: string | null;
  } | null;
};

export type ModuleRenewalRow = {
  purchase_id: number;
  name: string;
  ends_at: string;
  choice: "unanswered" | "continue" | "stop";
  can_choose: boolean;
  invoice_id: number | null;
  invoice_number: string | null;
  pay_until: string | null;
};

export type ModuleOrderCatalog = {
  club_id: number;
  active_member_count: number;
  subscription_months: number;
  offers: ModuleOrderOffer[];
  renewals?: ModuleRenewalRow[];
  counters?: ModuleRenewalCounter[];
};

export type ModuleRenewalCounter = {
  purchase_id: number;
  name: string;
  module_ids: string[];
  ends_at: string;
  days_left: number;
  active_member_count: number | null;
  unit_amount: string | null;
  minimum_amount: string | null;
  pricing_type: string | null;
  next_amount: string | null;
  currency: string;
  can_renew: boolean;
  invoice_id: number | null;
  invoice_number: string | null;
  access: "active" | "grace" | "readonly" | "off";
};

export type ModuleOrderResult = {
  invoice_id: number;
  invoice_number: string;
  order_id: number;
  total: string;
  currency: string;
  lines: { purchase_id: number; description: string; amount: string }[];
  notices: { code: string; module_id: string; bundle_name: string }[];
};

export function getModuleOrderCatalog(clubId: number) {
  return apiRequest<ModuleOrderCatalog>(`/api/clubs/${clubId}/module-order-catalog/`);
}

export function chooseModuleRenewal(clubId: number, purchaseId: number, choice: "continue" | "stop") {
  return apiRequest<{ purchase_id: number; choice: string }>(
    `/api/clubs/${clubId}/module-purchases/${purchaseId}/choice/`,
    { method: "POST", body: JSON.stringify({ choice }) },
  );
}

export function previewModuleRenewal(token: string) {
  const search = new URLSearchParams({ token });
  return apiRequest<{
    ok: boolean;
    title: string;
    body: string;
    confirm: string;
    done: boolean;
    closed: boolean;
    choice?: string;
  }>(`/api/module-renewals/?${search.toString()}`);
}

export function confirmModuleRenewal(token: string) {
  return apiRequest<{
    ok: boolean;
    title: string;
    body: string;
    confirm: string;
    done: boolean;
    closed: boolean;
  }>("/api/module-renewals/", { method: "POST", body: JSON.stringify({ token }) });
}

export function renewModulePurchase(clubId: number, purchaseId: number) {
  return apiRequest<ModuleOrderResult & { created: boolean }>(
    `/api/clubs/${clubId}/module-purchases/${purchaseId}/renew/`,
    { method: "POST", body: JSON.stringify({}) },
  );
}

export function createModuleOrder(clubId: number, input: { modules: string[]; bundles: number[] }) {
  return apiRequest<ModuleOrderResult>(`/api/clubs/${clubId}/module-orders/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function getClubFeePrices(params?: { feeTypeId?: number }, options?: ApiCallOptions) {
  const search = new URLSearchParams();
  if (params?.feeTypeId) {
    search.set("fee_type", String(params.feeTypeId));
  }
  const suffix = search.toString();
  return apiRequest<ClubFeePrice[]>(`/api/club-fee-prices/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

export function createClubFeePrice(input: {
  fee_type: number;
  amount: string;
  currency?: string;
  effective_from?: string;
  pricing_type?: ModuleFeePricingType;
  minimum_amount?: string | null;
  maximum_amount?: string | null;
}) {
  return apiRequest<ClubFeePrice>("/api/club-fee-prices/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export type ClubFeeBillingSchedule = {
  id: number;
  fee_type: number;
  fee_type_name: string;
  recurrence: "monthly" | "annual";
  next_run_on: string;
  end_on: string | null;
  last_run_on: string | null;
  all_active_clubs: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type ClubFeeBillingSkip = {
  club_id: number;
  club_name: string;
  fee_type_id: number;
  fee_name: string;
  reason: string;
  invoice_number: string;
};

export type ClubFeeBillingResult = {
  invoice_ids: number[];
  invoice_count: number;
  skipped: ClubFeeBillingSkip[];
  rebilled: Array<{ club_id: number; club_name: string; invoice_number: string }>;
  schedule_ids: number[];
  billed_on: string;
  period_year: number;
};

export type ClubFeeChargeStatus = {
  club_id: number;
  club_name: string;
  fee_type_id: number;
  fee_name: string;
  invoice_id: number;
  invoice_number: string;
  invoice_status: string;
  period_year: number;
};

export function getClubFeeBillingStatus(year: number) {
  return apiRequest<{ year: number; charges: ClubFeeChargeStatus[] }>(
    `/api/club-fee-billings/?year=${year}`,
  );
}

export type ClubFeeBillingPreviewInvoice = {
  club_id: number;
  club_name: string;
  currency: string;
  amount: string;
  fees: Array<{
    fee_type_id: number;
    fee_name: string;
    description: string;
    amount: string;
  }>;
};

export type ClubFeeBillingPreview = {
  invoices: ClubFeeBillingPreviewInvoice[];
  invoice_count: number;
  total: string;
  currency: string;
  skipped: Array<{
    club_id: number;
    club_name: string;
    fee_type_id: number | null;
    fee_name: string;
    reason: string;
    invoice_number: string;
  }>;
  void_count: number;
  voids: Array<{ club_id: number; club_name: string; invoice_number: string }>;
  email_count: number;
  billed_on: string;
  period_year: number;
};

export function previewClubFeeBilling(input: {
  fee_type_ids: number[];
  club_ids?: number[];
  billed_on: string;
  period_year?: number;
  rebill?: boolean;
  recurring?: boolean;
  recurrence?: "monthly" | "annual" | null;
}) {
  return apiRequest<ClubFeeBillingPreview>("/api/club-fee-billings/preview/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function createClubFeeBilling(input: {
  fee_type_ids: number[];
  club_ids?: number[];
  billed_on: string;
  period_year?: number;
  rebill?: boolean;
  recurring?: boolean;
  recurrence?: "monthly" | "annual" | null;
}) {
  return apiRequest<ClubFeeBillingResult>("/api/club-fee-billings/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function getClubFeeBillingSchedules(options?: ApiCallOptions) {
  return apiRequest<ClubFeeBillingSchedule[]>("/api/club-fee-billing-schedules/", {
    signal: options?.signal,
  });
}

export function deleteClubFeeBillingSchedule(id: number) {
  return apiRequest<void>(`/api/club-fee-billing-schedules/${id}/`, { method: "DELETE" });
}

export function updateClubFeeBillingSchedule(
  id: number,
  input: Partial<Pick<ClubFeeBillingSchedule, "is_active" | "end_on" | "next_run_on">>
) {
  return apiRequest<ClubFeeBillingSchedule>(`/api/club-fee-billing-schedules/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function getFinanceLicenseTypePolicy(licenseTypeId: number) {
  return apiRequest<LicenseTypePolicy>(`/api/license-types/${licenseTypeId}/policy/`);
}

export function updateFinanceLicenseTypePolicy(
  licenseTypeId: number,
  input: Partial<Omit<LicenseTypePolicy, "id" | "license_type" | "created_at" | "updated_at">>
) {
  return apiRequest<LicenseTypePolicy>(`/api/license-types/${licenseTypeId}/policy/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function confirmOrderPayment(
  orderId: number,
  payload: {
    stripe_payment_intent_id?: string;
    stripe_checkout_session_id?: string;
    stripe_invoice_id?: string;
    stripe_customer_id?: string;
    payment_method?: string;
    payment_provider?: string;
    payment_reference?: string;
    payment_notes?: string;
    paid_at?: string;
    card_brand?: string;
    card_last4?: string;
    card_exp_month?: number;
    card_exp_year?: number;
  } = {}
) {
  return apiRequest<FinanceOrder>(`/api/orders/${orderId}/confirm-payment/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type ExpenseCategory = {
  id: number;
  name: string;
  code: string;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type FinanceExpense = {
  id: number;
  expense_number: string;
  category: number;
  category_name: string;
  category_code: string;
  club: number | null;
  club_name: string | null;
  description: string;
  payee: string;
  amount: string;
  currency: string;
  expense_date: string;
  due_date: string | null;
  paid_at: string | null;
  status: "recorded" | "paid" | "void";
  payment_method: string;
  reference: string;
  notes: string;
  receipt_url?: string | null;
  created_by: number | null;
  created_at: string;
  updated_at: string;
};

export type FinanceReportAmountRow = {
  club_id?: number;
  club_name?: string;
  category_id?: number;
  category_code?: string;
  category_name?: string;
  amount: string;
};

export type FinanceReportResponse = {
  organization_name: string;
  currency: string;
  year: number;
  period_start: string;
  as_of: string;
  generated_at: string;
  methodology: string;
  opening: {
    cash: string;
    is_manual: boolean;
    notes: string;
  };
  income_statement: {
    revenue_license_fees: string;
    other_income: string;
    expenses_total: string;
    surplus: string;
    income_by_club: FinanceReportAmountRow[];
    other_income_by_category: FinanceReportAmountRow[];
    expenses_by_category: FinanceReportAmountRow[];
  };
  cash_movement: {
    opening_cash: string;
    receipts: string;
    other_income: string;
    disbursements: string;
    closing_cash: string;
  };
  balance_sheet: {
    assets: { cash: string; accounts_receivable: string; total: string };
    liabilities: { accounts_payable: string; total: string };
    equity: { net_assets: string; total: string };
    liabilities_and_equity_total: string;
  };
  registers: {
    other_income: Array<{
      id: number;
      income_number: string;
      income_date: string;
      category_name: string;
      payer: string;
      description: string;
      amount: string;
      status: string;
      reference: string;
    }>;
    expenses: Array<{
      id: number;
      expense_number: string;
      expense_date: string;
      category_name: string;
      payee: string;
      description: string;
      amount: string;
      status: string;
      club_name: string;
      paid_at: string | null;
      reference: string;
    }>;
    receivables: Array<{
      id: number;
      invoice_number: string;
      club_name: string;
      issued_at: string;
      amount: string;
    }>;
    payables: Array<{
      id: number;
      expense_number: string;
      payee: string;
      description: string;
      expense_date: string;
      amount: string;
    }>;
  };
  aging?: {
    buckets: Array<{
      key: string;
      count: number;
      amount: string;
      min_days: number;
      max_days: number | null;
    }>;
    by_party: Array<{ id: number | null; name: string; count: number; amount: string }>;
    total_count: number;
    total_amount: string;
  };
};

export type BankStatementLine = {
  id: number;
  booked_on: string;
  amount: string;
  direction: "credit" | "debit";
  description: string;
  reference: string;
  counterparty: string;
  status: "unmatched" | "matched" | "ignored";
  match_kind: string;
  payment: number | null;
  income: number | null;
  expense: number | null;
  match_label: string;
  matched_at: string | null;
};

export type BankStatementSummary = {
  line_count: number;
  unmatched_count: number;
  matched_count: number;
  ignored_count: number;
  matched_in: string;
  matched_out: string;
};

export type BankStatement = {
  id: number;
  statement_number: string;
  ledger: FinanceLedger;
  club: number | null;
  club_name?: string | null;
  period_start: string;
  period_end: string;
  opening_balance: string;
  closing_balance: string;
  currency: string;
  source_filename: string;
  source_format: "csv" | "camt053";
  status: "open" | "completed";
  unmatched_count?: number;
  line_count?: number;
  created_at: string;
  completed_at: string | null;
  lines?: BankStatementLine[];
  summary?: BankStatementSummary;
};

export type BankMatchCandidate = {
  kind: "payment" | "income" | "expense";
  id: number;
  label: string;
  amount: string;
  date: string;
  reference: string;
  score: number;
};

export type FinanceBudgetLine = {
  kind: "license_fees" | "income" | "expense";
  category: number | null;
  category_name: string;
  budget: string;
  actual: string;
  variance: string;
};

export type FinanceBudgetResponse = {
  year: number;
  ledger: FinanceLedger;
  club: number | null;
  currency: string;
  lines: FinanceBudgetLine[];
  totals: {
    budget_income: string;
    actual_income: string;
    budget_expense: string;
    actual_expense: string;
    budget_surplus: string;
    actual_surplus: string;
  };
};

export function getExpenseCategories(options?: ApiCallOptions & { activeOnly?: boolean }) {
  const search = new URLSearchParams();
  if (options?.activeOnly) {
    search.set("active", "1");
  }
  const suffix = search.toString();
  return apiRequest<ExpenseCategory[]>(`/api/expense-categories/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

export function createExpenseCategory(input: { name: string; sort_order?: number }) {
  return apiRequest<ExpenseCategory>("/api/expense-categories/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

type ExpenseQueryParams = {
  q?: string;
  status?: string;
  year?: number;
  category?: number;
};

type ExpensePageParams = ExpenseQueryParams & {
  page: number;
  pageSize: number;
};

function buildExpenseQuery(params?: ExpenseQueryParams) {
  const search = new URLSearchParams();
  if (params?.q) {
    search.set("q", params.q);
  }
  if (params?.status) {
    search.set("status", params.status);
  }
  if (params?.year) {
    search.set("year", String(params.year));
  }
  if (params?.category) {
    search.set("category", String(params.category));
  }
  return search;
}

export function getFinanceExpensesPage(params: ExpensePageParams, options?: ApiCallOptions) {
  const search = buildExpenseQuery(params);
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  const suffix = search.toString();
  return apiRequest<PaginatedResponse<FinanceExpense>>(`/api/expenses/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

export function getFinanceExpense(id: number) {
  return apiRequest<FinanceExpense>(`/api/expenses/${id}/`);
}

export function createFinanceExpense(input: {
  category: number;
  club?: number | null;
  description: string;
  payee?: string;
  amount: string;
  currency?: string;
  expense_date: string;
  due_date?: string;
  payment_method?: string;
  reference?: string;
  notes?: string;
  mark_paid?: boolean;
  paid_at?: string;
}) {
  return apiRequest<FinanceExpense>("/api/expenses/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateFinanceExpense(
  id: number,
  input: Partial<{
    category: number;
    club: number | null;
    description: string;
    payee: string;
    amount: string;
    expense_date: string;
    due_date: string | null;
    payment_method: string;
    reference: string;
    notes: string;
  }>
) {
  return apiRequest<FinanceExpense>(`/api/expenses/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function markFinanceExpensePaid(
  id: number,
  input?: { paid_at?: string; payment_method?: string; reference?: string }
) {
  return apiRequest<FinanceExpense>(`/api/expenses/${id}/mark-paid/`, {
    method: "POST",
    body: JSON.stringify(input ?? {}),
  });
}

export function voidFinanceExpense(id: number) {
  return apiRequest<FinanceExpense>(`/api/expenses/${id}/void/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export type IncomeCategory = {
  id: number;
  name: string;
  code: string;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type FinanceIncome = {
  id: number;
  income_number: string;
  category: number;
  category_name: string;
  category_code: string;
  club: number | null;
  club_name: string | null;
  description: string;
  payer: string;
  amount: string;
  currency: string;
  income_date: string;
  received_at: string | null;
  status: "received" | "void";
  payment_method: string;
  reference: string;
  notes: string;
  receipt_url?: string | null;
  created_by: number | null;
  created_at: string;
  updated_at: string;
};

type IncomeQueryParams = {
  q?: string;
  status?: string;
  year?: number;
  category?: number;
};

type IncomePageParams = IncomeQueryParams & {
  page: number;
  pageSize: number;
};

function buildIncomeQuery(params?: IncomeQueryParams) {
  const search = new URLSearchParams();
  if (params?.q) {
    search.set("q", params.q);
  }
  if (params?.status) {
    search.set("status", params.status);
  }
  if (params?.year) {
    search.set("year", String(params.year));
  }
  if (params?.category) {
    search.set("category", String(params.category));
  }
  return search;
}

export function getIncomeCategories(options?: ApiCallOptions & { activeOnly?: boolean }) {
  const search = new URLSearchParams();
  if (options?.activeOnly) {
    search.set("active", "1");
  }
  const suffix = search.toString();
  return apiRequest<IncomeCategory[]>(`/api/income-categories/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

export function getFinanceIncomesPage(params: IncomePageParams, options?: ApiCallOptions) {
  const search = buildIncomeQuery(params);
  search.set("page", String(params.page));
  search.set("page_size", String(params.pageSize));
  const suffix = search.toString();
  return apiRequest<PaginatedResponse<FinanceIncome>>(`/api/incomes/${suffix ? `?${suffix}` : ""}`, {
    signal: options?.signal,
  });
}

export function getFinanceIncome(id: number) {
  return apiRequest<FinanceIncome>(`/api/incomes/${id}/`);
}

export function createFinanceIncome(input: {
  category: number;
  club?: number | null;
  description: string;
  payer?: string;
  amount: string;
  currency?: string;
  income_date: string;
  payment_method?: string;
  reference?: string;
  notes?: string;
}) {
  return apiRequest<FinanceIncome>("/api/incomes/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateFinanceIncome(
  id: number,
  input: Partial<{
    category: number;
    club: number | null;
    description: string;
    payer: string;
    amount: string;
    income_date: string;
    payment_method: string;
    reference: string;
    notes: string;
  }>
) {
  return apiRequest<FinanceIncome>(`/api/incomes/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export function voidFinanceIncome(id: number) {
  return apiRequest<FinanceIncome>(`/api/incomes/${id}/void/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function getFinanceReport(year: number, options?: ApiCallOptions) {
  return apiRequest<FinanceReportResponse>(`/api/finance-reports/?year=${year}`, {
    signal: options?.signal,
  });
}

export function saveFinanceYearOpening(input: { year: number; opening_cash: string; notes?: string }) {
  return apiRequest<{ year: number; opening_cash: string; notes: string }>("/api/finance-year-openings/", {
    method: "PUT",
    body: JSON.stringify(input),
  });
}

export async function downloadFinanceReportExcel(year: number) {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/finance-reports/export/?year=${year}`, {
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
    },
  });
  if (!response.ok) {
    throw new Error("Failed to download the Excel report.");
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `LTF_financial_report_${year}.xlsx`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => window.URL.revokeObjectURL(url), 10000);
}

export function getFinanceBankStatements(options?: ApiCallOptions) {
  return apiRequest<BankStatement[] | PaginatedResponse<BankStatement>>("/api/bank-statements/", {
    signal: options?.signal,
  }).then((response) => unwrapListResponse(response));
}

export function getFinanceBankStatement(id: number) {
  return apiRequest<BankStatement>(`/api/bank-statements/${id}/`);
}

export function importFinanceBankStatement(file: File, opening?: string, closing?: string) {
  const form = new FormData();
  form.append("file", file);
  if (opening) form.append("opening_balance", opening);
  if (closing) form.append("closing_balance", closing);
  return apiRequest<BankStatement>("/api/bank-statements/import/", { method: "POST", body: form });
}

export function matchFinanceBankLine(statementId: number, input: { line: number; kind: string; id: number }) {
  return apiRequest<BankStatement>(`/api/bank-statements/${statementId}/match/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function unmatchFinanceBankLine(statementId: number, line: number) {
  return apiRequest<BankStatement>(`/api/bank-statements/${statementId}/unmatch/`, {
    method: "POST",
    body: JSON.stringify({ line }),
  });
}

export function ignoreFinanceBankLine(statementId: number, line: number) {
  return apiRequest<BankStatement>(`/api/bank-statements/${statementId}/ignore/`, {
    method: "POST",
    body: JSON.stringify({ line }),
  });
}

export function completeFinanceBankStatement(statementId: number) {
  return apiRequest<BankStatement>(`/api/bank-statements/${statementId}/complete/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function getFinanceBankSuggestions(statementId: number, line: number) {
  return apiRequest<{ line: number; candidates: BankMatchCandidate[] }>(
    `/api/bank-statements/${statementId}/suggestions/?line=${line}`
  );
}

export function getFinanceBudget(year: number, options?: ApiCallOptions) {
  return apiRequest<FinanceBudgetResponse>(`/api/finance-budgets/?year=${year}`, {
    signal: options?.signal,
  });
}

export function saveFinanceBudget(year: number, lines: Array<{ kind: string; category?: number | null; amount: string }>) {
  return apiRequest<FinanceBudgetResponse>("/api/finance-budgets/", {
    method: "PUT",
    body: JSON.stringify({ year, lines }),
  });
}

export type ModuleMonitorStatus = "active" | "renewal_window" | "grace" | "readonly" | "unpaid" | "switched_off";

export type ModuleMonitorCounts = {
  active: number;
  renewing: number;
  grace: number;
  readonly: number;
  switched_off: number;
  unpaid: number;
};

export type ModuleMonitorRow = {
  purchase_id: number;
  club_id: number;
  club_name: string;
  name: string;
  module_ids: string[];
  status: ModuleMonitorStatus;
  switched_off?: boolean;
  switched_off_reason?: string;
  switched_off_at?: string | null;
  ends_at: string | null;
  days_left: number | null;
  next_amount: string | null;
  unit_amount: string | null;
  minimum_amount: string | null;
  currency: string;
  invoice_id: number | null;
  invoice_number: string | null;
  invoice_age_days: number | null;
  invoice_status: string | null;
  refund_invoice_id: number | null;
  refund_invoice_number: string | null;
};

export type ModuleMonitorPayload = {
  counts: ModuleMonitorCounts;
  rows: ModuleMonitorRow[];
};

export function getModuleMonitor(params: { status?: string; q?: string } = {}) {
  const search = new URLSearchParams();
  if (params.status) search.set("status", params.status);
  if (params.q) search.set("q", params.q);
  const query = search.toString();
  return apiRequest<ModuleMonitorPayload>(`/api/module-monitor/${query ? `?${query}` : ""}`);
}

export function markModuleInvoicePaid(invoiceId: number, reason: string) {
  return apiRequest<{ invoice_id: number; status: string }>("/api/module-monitor/mark-paid/", {
    method: "POST",
    body: JSON.stringify({ invoice_id: invoiceId, reason }),
  });
}

export function grantModule(input: { clubId: number; moduleId: string; months?: number | null; reason: string }) {
  return apiRequest<{ purchase_id: number; ends_at: string | null }>("/api/module-monitor/grant/", {
    method: "POST",
    body: JSON.stringify({
      club_id: input.clubId,
      module_id: input.moduleId,
      months: input.months ?? null,
      reason: input.reason,
    }),
  });
}

export function cancelOrRefundModuleInvoice(invoiceId: number, reason: string) {
  return apiRequest<{ invoice_id: number; status: string }>("/api/module-monitor/cancel/", {
    method: "POST",
    body: JSON.stringify({ invoice_id: invoiceId, reason }),
  });
}
