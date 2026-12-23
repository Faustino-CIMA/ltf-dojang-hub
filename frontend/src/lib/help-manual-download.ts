import { API_URL } from "@/lib/api";
import { readActiveDeskHeader } from "@/lib/active-desk";
import { getToken } from "@/lib/auth";

const MANUAL_FILES: Record<string, string> = {
  lb: "LTF-Dojang-Hub-Benotzerhandbuch-LB.pdf",
  en: "LTF-Dojang-Hub-User-Manual-EN.pdf",
  de: "LTF-Dojang-Hub-Benutzerhandbuch-DE.pdf",
  fr: "LTF-Dojang-Hub-Manuel-utilisateur-FR.pdf",
};

export async function downloadHelpManual(lang: string) {
  const filename = MANUAL_FILES[lang] ?? MANUAL_FILES.en;
  const token = getToken();
  const desk = readActiveDeskHeader();
  const response = await fetch(`${API_URL}/api/help/manual/?lang=${encodeURIComponent(lang)}`, {
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...(desk ? { "X-Desk": desk } : {}),
    },
  });
  if (!response.ok) {
    throw new Error("manual");
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
