import { API_URL } from "@/lib/api";
import { readActiveDeskHeader } from "@/lib/active-desk";
import { getToken } from "@/lib/auth";
import { ImportApiError } from "@/lib/import-failure";

export type ImportSheet = {
  key: string;
  headers: string[];
  fields: string[];
  suggested: Record<string, string>;
  required?: string[];
  required_any?: string[][];
  samples?: Record<string, string[]>;
  saved: { id: number; name: string; mapping: Record<string, string> } | null;
};

export type ImportUpload = {
  id: number;
  warnings: { code: string; sheet?: string }[];
  numbers_included: boolean;
  sheets: ImportSheet[];
  unmatched?: { name: string; headers: string[] }[];
};

export type ImportParseOptions = {
  csvSheet?: string;
  sheets?: string[];
  sheetMap?: Record<string, string>;
};

export type ImportRow = {
  sheet: string;
  line: number;
  status: "ok" | "warning" | "error";
  action: "create" | "update" | "skip" | "remove";
  codes: string[];
  field_errors?: { field: string; code: string }[];
  stored_date: string;
  preview: Record<string, string>;
};

export type ImportReport = {
  counts: { ok: number; warning: number; error: number; create: number; update: number; skip: number; remove?: number };
  rows: ImportRow[];
  truncated: boolean;
  saved: boolean;
  dry_run: boolean;
  error_rows?: { sheet: string; line: number; codes: string[]; preview: Record<string, string> }[];
  skip_errors?: boolean;
};

async function authorizedFetch(path: string, init: RequestInit = {}) {
  const token = getToken();
  const desk = readActiveDeskHeader();
  return fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...(desk ? { "X-Desk": desk } : {}),
      ...init.headers,
    },
  });
}

async function rejectUnlessOk(response: Response) {
  if (response.ok) {
    return;
  }
  let detail = "";
  let sheets: string[] = [];
  try {
    const body = (await response.json()) as { detail?: unknown; sheets?: unknown };
    if (typeof body.detail === "string") {
      detail = body.detail;
    }
    if (Array.isArray(body.sheets)) {
      sheets = body.sheets.filter((item): item is string => typeof item === "string" && item.length > 0);
    }
  } catch {
    detail = "";
  }
  throw new ImportApiError(detail, sheets);
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export async function downloadImportTemplate(fileFormat: "csv" | "xlsx", locale: string, sheets: string[] = []) {
  const selected = sheets.length ? `&sheets=${encodeURIComponent(sheets.join(","))}` : "";
  const response = await authorizedFetch(
    `/api/club-data/import/template/?file_format=${fileFormat}&locale=${encodeURIComponent(locale)}${selected}`,
  );
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  const blob = await response.blob();
  saveBlob(blob, fileFormat === "csv" ? "club-import-template.zip" : "club-import-template.xlsx");
}

export async function uploadImportFile(file: File, options: ImportParseOptions = {}): Promise<ImportUpload> {
  const body = new FormData();
  body.append("file", file);
  if (options.csvSheet) {
    body.append("csv_sheet", options.csvSheet);
  }
  if (options.sheets?.length) {
    body.append("sheets", options.sheets.join(","));
  }
  if (options.sheetMap) {
    body.append("sheet_map", JSON.stringify(options.sheetMap));
  }
  const response = await authorizedFetch("/api/club-data/import/", { method: "POST", body });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as ImportUpload;
}

export async function listImportMappings(sheet: string) {
  const response = await authorizedFetch(`/api/club-data/import/mappings/?sheet=${encodeURIComponent(sheet)}`);
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as { id: number; name: string; sheet: string; mapping: Record<string, string> }[];
}

export async function deleteImportMapping(id: number) {
  const response = await authorizedFetch(`/api/club-data/import/mappings/?id=${id}`, { method: "DELETE" });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
}

export async function saveImportMapping(payload: {
  name: string;
  sheet: string;
  headers: string[];
  mapping: Record<string, string>;
}) {
  const response = await authorizedFetch("/api/club-data/import/mappings/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
}

export async function describeImport(uploadId: number, options: ImportParseOptions): Promise<ImportUpload> {
  const response = await authorizedFetch(`/api/club-data/import/${uploadId}/describe/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      csv_sheet: options.csvSheet,
      sheets: options.sheets,
      sheet_map: options.sheetMap,
    }),
  });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as ImportUpload;
}

export async function checkImport(
  uploadId: number,
  mapping: Record<string, Record<string, string>>,
  actions: Record<string, string>,
  dryRun: boolean,
  options: ImportParseOptions = {},
): Promise<ImportReport> {
  const path = dryRun ? "dry-run" : "check";
  const response = await authorizedFetch(`/api/club-data/import/${uploadId}/${path}/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      mapping,
      actions,
      csv_sheet: options.csvSheet,
      sheets: options.sheets,
      sheet_map: options.sheetMap,
    }),
  });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as ImportReport;
}

export type ImportBatch = {
  id: number;
  status: "queued" | "running" | "succeeded" | "failed";
  rows_done: number;
  rows_total: number;
  counts: { created?: number; updated?: number; skipped?: number; errors?: number };
  late_errors: { sheet: string; line: number; code: string }[];
  grades_included: boolean;
  grades_not_undone: boolean;
  undone: boolean;
  undo_open: boolean;
  grades_kept?: number;
  members_kept?: number;
};

export async function commitImport(
  uploadId: number,
  mapping: Record<string, Record<string, string>>,
  actions: Record<string, string>,
  options: ImportParseOptions = {},
): Promise<ImportBatch> {
  const response = await authorizedFetch(`/api/club-data/import/${uploadId}/commit/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      mapping,
      actions,
      csv_sheet: options.csvSheet,
      sheets: options.sheets,
      sheet_map: options.sheetMap,
    }),
  });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as ImportBatch;
}

export async function readImportBatch(batchId: number): Promise<ImportBatch> {
  const response = await authorizedFetch(`/api/club-data/import/batches/${batchId}/`);
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as ImportBatch;
}

export async function downloadImportResult(batchId: number, fileFormat: "csv" | "json") {
  const response = await authorizedFetch(
    `/api/club-data/import/batches/${batchId}/result/?file_format=${fileFormat}`,
  );
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  const blob = await response.blob();
  saveBlob(blob, `import-result-${batchId}.${fileFormat}`);
}

export async function undoImport(batchId: number, typed: string): Promise<ImportBatch> {
  const response = await authorizedFetch(`/api/club-data/import/batches/${batchId}/undo/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ batch_id: typed }),
  });
  if (!response.ok) {
    await rejectUnlessOk(response);
  }
  return (await response.json()) as ImportBatch;
}
