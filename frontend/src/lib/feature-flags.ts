"use client";

import { useCallback, useSyncExternalStore } from "react";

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

type Listener = () => void;

let federationState: FederationFeatures = FEDERATION_FEATURE_DEFAULTS;
let federationVersion = 0;
let federationLoad: Promise<FederationFeatures> | null = null;
const federationListeners = new Set<Listener>();

const clubState = new Map<number, ClubFeatures>();
const clubVersions = new Map<number, number>();
const clubLoads = new Map<number, Promise<ClubFeatures>>();
const clubListeners = new Set<Listener>();

function emitFederation() {
  federationListeners.forEach((listener) => listener());
}

function emitClub() {
  clubListeners.forEach((listener) => listener());
}

export function publishFederationFeatures(features: FederationFeatures) {
  federationVersion += 1;
  federationState = features;
  emitFederation();
}

export function publishClubFeatures(clubId: number, features: ClubFeatures) {
  clubVersions.set(clubId, (clubVersions.get(clubId) ?? 0) + 1);
  clubState.set(clubId, features);
  emitClub();
}

export function resetFeatureStoresForTests() {
  federationState = FEDERATION_FEATURE_DEFAULTS;
  federationVersion = 0;
  federationLoad = null;
  clubState.clear();
  clubVersions.clear();
  clubLoads.clear();
  emitFederation();
  emitClub();
}

function subscribeFederation(listener: Listener) {
  federationListeners.add(listener);
  if (!federationLoad) {
    federationLoad = loadFederationFeatures().catch(() => {
      federationLoad = null;
      return federationState;
    });
  }
  return () => {
    federationListeners.delete(listener);
  };
}

function subscribeClub(clubId: number | null, listener: Listener) {
  clubListeners.add(listener);
  if (clubId != null && !clubLoads.has(clubId)) {
    const pending = loadClubFeatures(clubId).catch(() => {
      clubLoads.delete(clubId);
      return clubState.get(clubId) ?? CLUB_FEATURE_DEFAULTS;
    });
    clubLoads.set(clubId, pending);
  }
  return () => {
    clubListeners.delete(listener);
  };
}

export function useFederationFeatures(): FederationFeatures {
  return useSyncExternalStore(subscribeFederation, () => federationState, () => FEDERATION_FEATURE_DEFAULTS);
}

export function useClubFeatures(clubId: number | null): ClubFeatures {
  const subscribe = useCallback((listener: Listener) => subscribeClub(clubId, listener), [clubId]);
  const snapshot = useCallback(() => (clubId == null ? CLUB_FEATURE_DEFAULTS : clubState.get(clubId) ?? CLUB_FEATURE_DEFAULTS), [clubId]);
  return useSyncExternalStore(subscribe, snapshot, () => CLUB_FEATURE_DEFAULTS);
}

export function loadFederationFeatures() {
  const version = federationVersion;
  return apiRequest<{ features?: Partial<FederationFeatures> }>("/api/federation-profile/").then((row) => {
    const next = mergeFederationFeatures(row.features);
    if (federationVersion === version) {
      publishFederationFeatures(next);
    }
    return federationState;
  });
}

export function loadClubFeatures(clubId: number) {
  const version = clubVersions.get(clubId) ?? 0;
  return apiRequest<{ features?: Partial<ClubFeatures> }>(`/api/clubs/${clubId}/`).then((row) => {
    const next = mergeClubFeatures(row.features);
    if ((clubVersions.get(clubId) ?? 0) === version) {
      publishClubFeatures(clubId, next);
    }
    return clubState.get(clubId) ?? next;
  });
}

export function saveFederationFeatures(features: FederationFeatures) {
  const previous = federationState;
  publishFederationFeatures(features);
  return apiRequest<{ features?: Partial<FederationFeatures> }>("/api/federation-profile/", {
    method: "PATCH",
    body: JSON.stringify({ features }),
  })
    .then((row) => {
      const saved = mergeFederationFeatures(row.features);
      publishFederationFeatures(saved);
      return saved;
    })
    .catch((error: unknown) => {
      publishFederationFeatures(previous);
      throw error;
    });
}

export function saveClubFeatures(clubId: number, features: ClubFeatures) {
  const previous = clubState.get(clubId) ?? CLUB_FEATURE_DEFAULTS;
  publishClubFeatures(clubId, features);
  return apiRequest<{ features?: Partial<ClubFeatures> }>(`/api/clubs/${clubId}/`, {
    method: "PATCH",
    body: JSON.stringify({ features }),
  })
    .then((row) => {
      const saved = mergeClubFeatures(row.features);
      publishClubFeatures(clubId, saved);
      return saved;
    })
    .catch((error: unknown) => {
      publishClubFeatures(clubId, previous);
      throw error;
    });
}
