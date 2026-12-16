import { readActiveDeskHeader } from "./active-desk";
import { API_URL } from "./api";
import { getToken } from "./auth";
import { downloadPdfFile, filenameFromContentDisposition } from "./print-job-pdf";

type ErrorPayload = {
  detail?: string;
  message?: string;
  error?: string;
};

export async function downloadInvoicePdf(invoiceId: number) {
  await downloadPdf(`/api/invoices/${invoiceId}/pdf/`, "invoice.pdf", "Failed to download invoice PDF.");
}

export async function downloadCreditNotePdf(invoiceId: number, noteId: number) {
  await downloadPdf(
    `/api/invoices/${invoiceId}/credit-notes/${noteId}/pdf/`,
    "credit-note.pdf",
    "Failed to download credit note PDF.",
  );
}

/** @deprecated Use downloadInvoicePdf. Kept so older imports still save a file. */
export const openInvoicePdf = downloadInvoicePdf;

/** @deprecated Use downloadCreditNotePdf. Kept so older imports still save a file. */
export const openCreditNotePdf = downloadCreditNotePdf;

async function downloadPdf(path: string, filenameFallback: string, fallback: string) {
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
  const filename = filenameFromContentDisposition(response.headers.get("Content-Disposition")) || filenameFallback;
  downloadPdfFile(blob, filename);
}
