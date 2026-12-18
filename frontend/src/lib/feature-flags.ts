import { apiRequest } from "@/lib/api";

export type FederationFeatures = {
  national_team: boolean;
  ltf_data_import: boolean;
  allow_clubs_print_license_cards: boolean;
};

export type ClubFeatures = {
  data: boolean;
  training: boolean;
  promotion: boolean;
  shop: boolean;
  families: boolean;
  documents: boolean;
  subsidies: boolean;
  medico: boolean;
  teams: boolean;
  calendar: boolean;
};

export const FEDERATION_FEATURE_DEFAULTS: FederationFeatures = {
  national_team: true,
  ltf_data_import: true,
  allow_clubs_print_license_cards: false,
};

export const CLUB_FEATURE_DEFAULTS: ClubFeatures = {
  data: true,
  training: true,
  promotion: true,
  shop: true,
  families: true,
  documents: true,
  subsidies: true,
  medico: true,
  teams: true,
  calendar: true,
};

function merge<T extends Record<string, boolean>>(stored: Partial<T> | undefined, defaults: T): T {
  const next = { ...defaults };
  if (!stored) {
    return next;
  }
  (Object.keys(defaults) as (keyof T)[]).forEach((key) => {
    if (typeof stored[key] === "boolean") {
      next[key] = stored[key] as T[keyof T];
    }
  });
  return next;
}

export function mergeFederationFeatures(stored?: Partial<FederationFeatures>): FederationFeatures {
  return merge(stored, FEDERATION_FEATURE_DEFAULTS);
}

export function mergeClubFeatures(stored?: Partial<ClubFeatures>): ClubFeatures {
  return merge(stored, CLUB_FEATURE_DEFAULTS);
}

export function ltfNavKeeps(id: string, features: FederationFeatures): boolean {
  if (id === "national-team") {
    return features.national_team;
  }
  return true;
}

export function clubNavKeeps(id: string, features: ClubFeatures, clubsMayPrint: boolean): boolean {
  if (id === "printing") {
    return clubsMayPrint;
  }
  if (id === "data") {
    return features.data;
  }
  if (id === "training") {
    return features.training;
  }
  if (id === "promotion") {
    return features.promotion;
  }
  if (id === "shop") {
    return features.shop;
  }
  if (id === "families") {
    return features.families;
  }
  if (id === "documents") {
    return features.documents;
  }
  if (id === "teams") {
    return features.teams;
  }
  if (id === "calendar") {
    return features.calendar;
  }
  return true;
}

export function loadFederationFeatures() {
  return apiRequest<{ features?: Partial<FederationFeatures> }>("/api/federation-profile/").then((row) =>
    mergeFederationFeatures(row.features),
  );
}

export function loadClubFeatures(clubId: number) {
  return apiRequest<{ features?: Partial<ClubFeatures> }>(`/api/clubs/${clubId}/`).then((row) =>
    mergeClubFeatures(row.features),
  );
}

export function saveFederationFeatures(features: FederationFeatures) {
  return apiRequest<{ features?: Partial<FederationFeatures> }>("/api/federation-profile/", {
    method: "PATCH",
    body: JSON.stringify({ features }),
  }).then((row) => mergeFederationFeatures(row.features));
}

export function saveClubFeatures(clubId: number, features: ClubFeatures) {
  return apiRequest<{ features?: Partial<ClubFeatures> }>(`/api/clubs/${clubId}/`, {
    method: "PATCH",
    body: JSON.stringify({ features }),
  }).then((row) => mergeClubFeatures(row.features));
}
