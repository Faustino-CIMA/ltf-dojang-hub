import { clubAttentionSeverity, financeQueueLabelKey, ltfAdminItemSeverity } from "./overview-attention";

describe("Overview attention severities", () => {
  it("keeps LTF Admin severities and marks expiring licenses as a warning", () => {
    expect(ltfAdminItemSeverity("members_without_active_or_pending_license", "critical")).toBe("critical");
    expect(ltfAdminItemSeverity("clubs_without_admin", "warning")).toBe("warning");
    expect(ltfAdminItemSeverity("paid_pending_transfers", "warning")).toBe("warning");
    expect(ltfAdminItemSeverity("members_missing_ltf_licenseid", "info")).toBe("info");
    expect(ltfAdminItemSeverity("expiring")).toBe("warning");
  });

  it("uses one severity scale on the club desk", () => {
    expect(clubAttentionSeverity("no-licence")).toBe("critical");
    expect(clubAttentionSeverity("expiring")).toBe("warning");
    expect(clubAttentionSeverity("overdue")).toBe("warning");
    expect(clubAttentionSeverity("transfers")).toBe("warning");
    expect(clubAttentionSeverity("missing-id")).toBe("info");
    expect(clubAttentionSeverity("missing-dob")).toBe("info");
  });

  it("names receivables older than 90 days instead of leaving the raw key", () => {
    expect(financeQueueLabelKey("receivables_90_plus")).toBe("overviewActionReceivables90Plus");
    expect(financeQueueLabelKey("receivables_90_plus")).not.toBe("receivables_90_plus");
  });
});
