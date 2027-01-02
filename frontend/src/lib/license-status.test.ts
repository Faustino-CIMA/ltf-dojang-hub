import { licenseStatusLabel, licenseStatusTone } from "./license-status";

const labels = {
  pending: "Pending",
  active: "Active",
  expired: "Expired",
  revoked: "Revoked",
  suspended: "Suspended",
  cancelled: "Cancelled",
};

describe("licenseStatusLabel", () => {
  it("names expired, suspended, and cancelled from the stored status", () => {
    expect(licenseStatusLabel("expired", labels)).toBe("Expired");
    expect(licenseStatusLabel("suspended", labels)).toBe("Suspended");
    expect(licenseStatusLabel("cancelled", labels)).toBe("Cancelled");
  });
});

describe("licenseStatusTone", () => {
  it("marks an expired license as neutral and a suspended license as danger", () => {
    expect(licenseStatusTone("expired")).toBe("neutral");
    expect(licenseStatusTone("suspended")).toBe("danger");
    expect(licenseStatusTone("active")).toBe("success");
  });
});
