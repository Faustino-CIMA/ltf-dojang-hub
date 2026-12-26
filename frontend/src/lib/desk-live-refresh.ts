"use client";

import { useEffect, useRef } from "react";

export const DESK_REFRESH_CHANNEL = "ltf-desk-refresh";
export const DESK_REFRESH_STORAGE_KEY = "ltf-desk-refresh";
export const DESK_REFRESH_EVENT = "ltf-desk-refresh";
export const DESK_LIVE_REFRESH_INTERVAL_MS = 30000;

export type DeskRefreshTopic = "license-cancellation";

type DeskRefreshPayload = {
  topic: DeskRefreshTopic;
  at: number;
};

function readPayload(value: unknown): DeskRefreshPayload | null {
  if (!value || typeof value !== "object") {
    return null;
  }
  const topic = (value as { topic?: unknown }).topic;
  const at = (value as { at?: unknown }).at;
  if (topic !== "license-cancellation" || typeof at !== "number") {
    return null;
  }
  return { topic, at };
}

/** Tell other tabs and desks that a cancellation request changed. */
export function publishDeskRefresh(topic: DeskRefreshTopic = "license-cancellation") {
  if (typeof window === "undefined") {
    return;
  }
  const payload: DeskRefreshPayload = { topic, at: Date.now() };
  try {
    const channel = new BroadcastChannel(DESK_REFRESH_CHANNEL);
    channel.postMessage(payload);
    channel.close();
  } catch {
    // BroadcastChannel is missing in some test environments.
  }
  try {
    window.localStorage.setItem(DESK_REFRESH_STORAGE_KEY, JSON.stringify(payload));
  } catch {
    // Private mode can refuse storage writes.
  }
  window.dispatchEvent(new CustomEvent(DESK_REFRESH_EVENT, { detail: payload }));
}

export function subscribeDeskRefresh(onRefresh: () => void) {
  if (typeof window === "undefined") {
    return () => undefined;
  }

  const handlePayload = (value: unknown) => {
    if (readPayload(value)) {
      onRefresh();
    }
  };

  const onCustom = (event: Event) => {
    handlePayload((event as CustomEvent).detail);
  };
  const onStorage = (event: StorageEvent) => {
    if (event.key !== DESK_REFRESH_STORAGE_KEY || !event.newValue) {
      return;
    }
    try {
      handlePayload(JSON.parse(event.newValue) as unknown);
    } catch {
      return;
    }
  };

  let channel: BroadcastChannel | null = null;
  try {
    channel = new BroadcastChannel(DESK_REFRESH_CHANNEL);
    channel.onmessage = (event: MessageEvent) => {
      handlePayload(event.data);
    };
  } catch {
    channel = null;
  }

  window.addEventListener(DESK_REFRESH_EVENT, onCustom);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(DESK_REFRESH_EVENT, onCustom);
    window.removeEventListener("storage", onStorage);
    channel?.close();
  };
}

/**
 * Refetch when this tab is visible: on a same-browser cancellation update,
 * on focus, and on a gentle poll. Hidden tabs stay quiet.
 */
export function useDeskLiveRefresh(
  onRefresh: () => void,
  options?: { intervalMs?: number; enabled?: boolean },
) {
  const intervalMs = options?.intervalMs ?? DESK_LIVE_REFRESH_INTERVAL_MS;
  const enabled = options?.enabled ?? true;
  const refreshRef = useRef(onRefresh);

  useEffect(() => {
    refreshRef.current = onRefresh;
  }, [onRefresh]);

  useEffect(() => {
    if (!enabled || typeof window === "undefined") {
      return;
    }

    const refreshIfVisible = () => {
      if (document.visibilityState === "visible") {
        refreshRef.current();
      }
    };

    const unsubscribe = subscribeDeskRefresh(() => {
      refreshRef.current();
    });
    const intervalId = window.setInterval(refreshIfVisible, intervalMs);
    window.addEventListener("focus", refreshIfVisible);
    document.addEventListener("visibilitychange", refreshIfVisible);
    return () => {
      unsubscribe();
      window.clearInterval(intervalId);
      window.removeEventListener("focus", refreshIfVisible);
      document.removeEventListener("visibilitychange", refreshIfVisible);
    };
  }, [enabled, intervalMs]);
}
