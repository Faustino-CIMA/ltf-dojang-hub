export type LicenseStatusTone = "success" | "warning" | "neutral" | "danger";

export function licenseStatusTone(status: string): LicenseStatusTone {
  const normalized = status.trim().toLowerCase();
  if (normalized === "active") {
    return "success";
  }
  if (normalized === "pending") {
    return "warning";
  }
  if (normalized === "expired") {
    return "neutral";
  }
  if (normalized === "revoked" || normalized === "suspended" || normalized === "cancelled") {
    return "danger";
  }
  return "neutral";
}

export function licenseStatusLabel(
  status: string,
  labels: {
    pending: string;
    active: string;
    expired: string;
    revoked: string;
    suspended: string;
    cancelled: string;
  },
): string {
  const normalized = status.trim().toLowerCase();
  if (normalized === "pending") {
    return labels.pending;
  }
  if (normalized === "active") {
    return labels.active;
  }
  if (normalized === "expired") {
    return labels.expired;
  }
  if (normalized === "revoked") {
    return labels.revoked;
  }
  if (normalized === "suspended") {
    return labels.suspended;
  }
  if (normalized === "cancelled") {
    return labels.cancelled;
  }
  if (!normalized) {
    return "-";
  }
  return status.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}
