import { apiRequest, API_URL } from "./api";
import { getToken } from "./auth";
import { readActiveDeskHeader } from "./active-desk";

export type DisciplinarySettings = {
  defense_days: number;
  revocation_ban_days: number;
  appeal_days: number;
  current_regulation_id: number | null;
  regulations: DisciplinaryRegulationVersion[];
};

export type DisciplinaryRegulationVersion = {
  id: number;
  version: number;
  effective_on: string;
  filename: string;
  sha256: string;
  is_current: boolean;
  created_at: string;
};

export async function getDisciplinarySettings(): Promise<DisciplinarySettings> {
  return apiRequest<DisciplinarySettings>("/api/disciplinary/settings/");
}

export async function saveDisciplinarySettings(input: {
  defense_days: number;
  revocation_ban_days: number;
  appeal_days: number;
}): Promise<DisciplinarySettings> {
  return apiRequest<DisciplinarySettings>("/api/disciplinary/settings/", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export async function uploadDisciplinaryRegulation(input: {
  file: File;
  effective_on: string;
}): Promise<DisciplinaryRegulationVersion> {
  const body = new FormData();
  body.append("file", input.file);
  body.append("effective_on", input.effective_on);
  return apiRequest<DisciplinaryRegulationVersion>("/api/disciplinary/regulation-versions/", {
    method: "POST",
    body,
  });
}

export async function markDisciplinaryRegulationCurrent(
  versionId: number,
): Promise<DisciplinaryRegulationVersion> {
  return apiRequest<DisciplinaryRegulationVersion>(
    `/api/disciplinary/regulation-versions/${versionId}/current/`,
    { method: "POST" },
  );
}

export type DisciplinaryCaseListItem = {
  id: number;
  kind: string;
  status: string;
  subject_member: number;
  subject_name: string;
  subject_club: number | null;
  subject_club_name: string;
  proposed_sanction: string;
  suspend_immediately: boolean;
  auto_suspend_after_defense: boolean;
  defense_due_on: string | null;
  opened_at: string;
};

export type DisciplinaryDocument = {
  id: number;
  kind: string;
  filename: string;
  sha256: string;
  uploaded_at: string;
};

export type DisciplinarySubmission = {
  text: string;
  submitted_at: string | null;
  on_behalf_of_minor: boolean;
  recorded_by_ltf: boolean;
  replacement_count: number;
};

export type DisciplinaryCaseDetail = DisciplinaryCaseListItem & {
  summary: string;
  defense_days: number;
  revocation_ban_days: number;
  revocation_ban_mode: string;
  subject_ssn_missing: boolean;
  notified_at: string | null;
  defense_closed_at: string | null;
  decided_at: string | null;
  decision: string;
  decision_reason: string;
  suspension_starts_on: string | null;
  suspension_ends_on: string | null;
  revocation_ban_until: string | null;
  appeal_days: number;
  appeal_due_on: string | null;
  appeal_decision: string;
  appeal_decision_reason: string;
  regulation_version: number | null;
  license: number | null;
  guardian_email_missing: boolean;
  lifted_at: string | null;
  lift_reason: string;
  documents: DisciplinaryDocument[];
  defense: DisciplinarySubmission | null;
  appeal: DisciplinarySubmission | null;
  subject_is_minor: boolean;
  defense_open: boolean;
  appeal_open: boolean;
  events: { action: string; reason: string; created_at: string | null }[];
};

export type DisciplinaryMemberOption = {
  id: number;
  name: string;
  club_id: number | null;
  club_name: string;
  ssn_missing: boolean;
};

export type DisciplinaryClubOption = {
  id: number;
  name: string;
};

export async function getClubDisciplinaryAccess(): Promise<{ can_read_cases: boolean }> {
  return apiRequest<{ can_read_cases: boolean }>("/api/disciplinary/club-access/");
}

export async function listDisciplinaryCases(): Promise<DisciplinaryCaseListItem[]> {
  return apiRequest<DisciplinaryCaseListItem[]>("/api/disciplinary/cases/");
}

export async function getDisciplinaryCase(caseId: number): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/`);
}

export async function searchDisciplinaryMembers(
  query: string,
  clubId?: string,
): Promise<DisciplinaryMemberOption[]> {
  const params = new URLSearchParams();
  if (query.trim()) {
    params.set("q", query.trim());
  }
  if (clubId) {
    params.set("club", clubId);
  }
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<DisciplinaryMemberOption[]>(`/api/disciplinary/members/${suffix}`);
}

export async function listDisciplinaryClubs(): Promise<DisciplinaryClubOption[]> {
  return apiRequest<DisciplinaryClubOption[]>("/api/disciplinary/clubs/");
}

export async function createDisciplinaryDraft(input: {
  subject_member: number;
  summary: string;
  proposed_sanction: string;
  suspend_immediately: boolean;
  auto_suspend_after_defense: boolean;
  defense_days: number;
  revocation_ban_days: number;
  revocation_ban_mode: string;
  appeal_days: number;
}): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>("/api/disciplinary/cases/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function uploadDisciplinaryEvidence(caseId: number, file: File): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("file", file);
  await apiRequest(`/api/disciplinary/cases/${caseId}/evidence/`, {
    method: "POST",
    body,
  });
  return getDisciplinaryCase(caseId);
}

export async function notifyDisciplinaryCase(caseId: number): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/notify/`, {
    method: "POST",
  });
}

export async function recordDisciplinaryDefense(
  caseId: number,
  text: string,
  files: File[],
): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("text", text);
  for (const file of files) {
    body.append("files", file);
  }
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/defense/`, {
    method: "POST",
    body,
  });
}

export async function recordDisciplinaryDecision(
  caseId: number,
  input: Record<string, string>,
): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/decision/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function recordDisciplinaryAppeal(
  caseId: number,
  text: string,
  files: File[],
): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("text", text);
  for (const file of files) {
    body.append("files", file);
  }
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/appeal/`, {
    method: "POST",
    body,
  });
}

export async function recordDisciplinaryAppealDecision(
  caseId: number,
  input: Record<string, string>,
): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/appeal-decision/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function liftDisciplinarySanction(
  caseId: number,
  liftReason: string,
): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/lift/`, {
    method: "POST",
    body: JSON.stringify({ lift_reason: liftReason }),
  });
}

export async function closeDisciplinaryCase(caseId: number): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/close/`, {
    method: "POST",
  });
}

export async function withdrawDisciplinaryCase(caseId: number): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/cases/${caseId}/withdraw/`, {
    method: "POST",
  });
}

export async function listMyDisciplinaryCases(): Promise<DisciplinaryCaseDetail[]> {
  return apiRequest<DisciplinaryCaseDetail[]>("/api/disciplinary/my-cases/");
}

export async function submitMyDisciplinaryDefense(
  caseId: number,
  text: string,
  files: File[],
): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("text", text);
  for (const file of files) {
    body.append("files", file);
  }
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/my-cases/${caseId}/defense/`, {
    method: "POST",
    body,
  });
}

export async function submitMyDisciplinaryAppeal(
  caseId: number,
  text: string,
  files: File[],
): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("text", text);
  for (const file of files) {
    body.append("files", file);
  }
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/my-cases/${caseId}/appeal/`, {
    method: "POST",
    body,
  });
}

export async function getTokenDisciplinaryCase(token: string): Promise<DisciplinaryCaseDetail> {
  return apiRequest<DisciplinaryCaseDetail>(`/api/disciplinary/respond/${encodeURIComponent(token)}/`);
}

export async function submitTokenDisciplinaryDefense(
  token: string,
  text: string,
  files: File[],
): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("text", text);
  for (const file of files) {
    body.append("files", file);
  }
  return apiRequest<DisciplinaryCaseDetail>(
    `/api/disciplinary/respond/${encodeURIComponent(token)}/defense/`,
    { method: "POST", body },
  );
}

export async function submitTokenDisciplinaryAppeal(
  token: string,
  text: string,
  files: File[],
): Promise<DisciplinaryCaseDetail> {
  const body = new FormData();
  body.append("text", text);
  for (const file of files) {
    body.append("files", file);
  }
  return apiRequest<DisciplinaryCaseDetail>(
    `/api/disciplinary/respond/${encodeURIComponent(token)}/appeal/`,
    { method: "POST", body },
  );
}

export async function downloadDisciplinaryDocument(path: string, filename: string): Promise<void> {
  const token = getToken();
  const desk = readActiveDeskHeader();
  const response = await fetch(`${API_URL}${path}`, {
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...(desk ? { "X-Desk": desk } : {}),
    },
  });
  if (!response.ok) {
    throw new Error("download_failed");
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
