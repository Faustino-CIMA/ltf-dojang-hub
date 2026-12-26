import { renderHook } from "@testing-library/react";

import {
  DESK_REFRESH_EVENT,
  DESK_REFRESH_STORAGE_KEY,
  publishDeskRefresh,
  subscribeDeskRefresh,
  useDeskLiveRefresh,
} from "./desk-live-refresh";

describe("desk live refresh", () => {
  it("notifies the same tab when a cancellation is published", () => {
    const onRefresh = jest.fn();
    const stop = subscribeDeskRefresh(onRefresh);
    publishDeskRefresh();
    expect(onRefresh).toHaveBeenCalledTimes(1);
    stop();
    publishDeskRefresh();
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });

  it("refetches when another tab writes the storage key", () => {
    const onRefresh = jest.fn();
    const stop = subscribeDeskRefresh(onRefresh);
    window.dispatchEvent(
      new StorageEvent("storage", {
        key: DESK_REFRESH_STORAGE_KEY,
        newValue: JSON.stringify({ topic: "license-cancellation", at: Date.now() }),
      }),
    );
    expect(onRefresh).toHaveBeenCalledTimes(1);
    stop();
  });

  it("polls only while the tab is visible", () => {
    jest.useFakeTimers();
    const onRefresh = jest.fn();
    Object.defineProperty(document, "visibilityState", { configurable: true, value: "visible" });
    const { unmount } = renderHook(() => useDeskLiveRefresh(onRefresh, { intervalMs: 1000 }));
    jest.advanceTimersByTime(1000);
    expect(onRefresh).toHaveBeenCalledTimes(1);

    Object.defineProperty(document, "visibilityState", { configurable: true, value: "hidden" });
    jest.advanceTimersByTime(1000);
    expect(onRefresh).toHaveBeenCalledTimes(1);

    Object.defineProperty(document, "visibilityState", { configurable: true, value: "visible" });
    document.dispatchEvent(new Event("visibilitychange"));
    expect(onRefresh).toHaveBeenCalledTimes(2);

    window.dispatchEvent(new CustomEvent(DESK_REFRESH_EVENT, { detail: { topic: "license-cancellation", at: 1 } }));
    expect(onRefresh).toHaveBeenCalledTimes(3);
    unmount();
    jest.clearAllTimers();
    jest.useRealTimers();
  });
});
