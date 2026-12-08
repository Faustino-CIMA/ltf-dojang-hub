import { signaturePollDelay } from "./signature-poll";

describe("signature poll delay", () => {
  it("starts at 2 seconds and slows to 5 after a minute", () => {
    expect(signaturePollDelay(0)).toBe(2000);
    expect(signaturePollDelay(59_000)).toBe(2000);
    expect(signaturePollDelay(60_000)).toBe(5000);
  });
});
