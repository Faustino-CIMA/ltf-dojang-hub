import { clubNavKeeps, FEDERATION_FEATURE_DEFAULTS, ltfNavKeeps, mergeClubFeatures } from "./feature-flags";

describe("feature navigation", () => {
  it("keeps national team until the federation turns it off", () => {
    expect(ltfNavKeeps("national-team", FEDERATION_FEATURE_DEFAULTS)).toBe(true);
    expect(ltfNavKeeps("national-team", { ...FEDERATION_FEATURE_DEFAULTS, national_team: false })).toBe(false);
    expect(ltfNavKeeps("members", FEDERATION_FEATURE_DEFAULTS)).toBe(true);
  });

  it("hides a club screen when its switch is off and hides printing until LTF allows it", () => {
    const features = mergeClubFeatures({ shop: false });
    expect(clubNavKeeps("shop", features, false)).toBe(false);
    expect(clubNavKeeps("training", features, false)).toBe(true);
    expect(clubNavKeeps("printing", features, false)).toBe(false);
    expect(clubNavKeeps("printing", features, true)).toBe(true);
    expect(clubNavKeeps("data", mergeClubFeatures({ data: false }), true)).toBe(false);
  });
});
