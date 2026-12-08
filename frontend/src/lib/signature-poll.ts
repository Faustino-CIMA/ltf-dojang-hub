/** First minute of a signing code polls every 2 seconds, then every 5. */
export function signaturePollDelay(waitingMs: number): number {
  return waitingMs >= 60_000 ? 5_000 : 2_000;
}

export function signatureBlobFromBase64(value: string): Blob {
  const binary = atob(value);
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return new Blob([bytes], { type: "image/png" });
}

export const SIGNATURE_QR_QUERY = "(hover: hover) and (pointer: fine) and (min-width: 768px)";

export function signatureQrScreen(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia(SIGNATURE_QR_QUERY).matches;
}
