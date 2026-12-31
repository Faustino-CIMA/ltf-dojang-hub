import { apiRequest } from "./api";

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
