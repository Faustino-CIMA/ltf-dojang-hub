import { readFileSync } from "node:fs";
import { join } from "node:path";

import { clearJoinDraft, readJoinDraft, writeJoinDraft } from "./join-draft";

describe("join draft", () => {
  afterEach(() => {
    clearJoinDraft("token-a");
    clearJoinDraft("token-b");
  });

  it("reads a last name back for the same token only", () => {
    writeJoinDraft("token-a", { kind: "adult", step: "about", lastName: "Keller" });
    expect(readJoinDraft("token-a")?.lastName).toBe("Keller");
    expect(readJoinDraft("token-b")).toBeNull();
  });

  it("does not mention browser storage", () => {
    const files = ["join-draft.ts", "join-language-step.tsx", "adult-join-form.tsx", "child-join-form.tsx"];
    for (const name of files) {
      const source = readFileSync(join(__dirname, name), "utf8");
      expect(source).not.toMatch(/localStorage/);
      expect(source).not.toMatch(/sessionStorage/);
    }
  });
});
