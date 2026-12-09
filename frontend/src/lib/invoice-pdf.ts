import { readActiveDeskHeader } from "./active-desk";
import { API_URL } from "./api";
import { getToken } from "./auth";

type ErrorPayload = {
  detail?: string;
  message?: string;
  error?: string;
};

export async function openInvoicePdf(invoiceId: number) {
  await openPdf(`/api/invoices/${invoiceId}/pdf/`, "Failed to download invoice PDF.");
}

export async function openCreditNotePdf(invoiceId: number, noteId: number) {
  await openPdf(
    `/api/invoices/${invoiceId}/credit-notes/${noteId}/pdf/`,
    "Failed to download credit note PDF.",
  );
}

async function openPdf(path: string, fallback: string) {
  const token = getToken();
  const deskHeader = readActiveDeskHeader();
  const response = await fetch(`${API_URL}${path}`, {
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...(deskHeader ? { "X-Desk": deskHeader } : {}),
    },
  });

  if (!response.ok) {
    const contentType = response.headers.get("content-type");
    const message = await response.text();
    let normalizedMessage = fallback;
    if (contentType?.includes("application/json") && message) {
      try {
        const parsed = JSON.parse(message) as ErrorPayload;
        normalizedMessage = parsed.detail || parsed.message || parsed.error || normalizedMessage;
      } catch {
        normalizedMessage = message || normalizedMessage;
      }
    } else if (message) {
      normalizedMessage = message;
    }
    throw new Error(normalizedMessage);
  }

  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  window.open(url, "_blank", "noopener,noreferrer");
  window.setTimeout(() => window.URL.revokeObjectURL(url), 10000);
}
