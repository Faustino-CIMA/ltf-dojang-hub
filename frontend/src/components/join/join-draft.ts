/**
 * The join draft lives only in this module.
 * A language change remounts the page and reads it back.
 * A refresh builds a new map, so the draft is gone.
 * Do not store this draft in the browser, and do not log it.
 * The social security number and the signature image stay in this map.
 */

export type JoinDraft = {
  kind: "adult" | "child";
  step: string;
  lastName?: string;
  [key: string]: unknown;
};

const drafts = new Map<string, JoinDraft>();

export function readJoinDraft(token: string): JoinDraft | null {
  return drafts.get(token) ?? null;
}

export function writeJoinDraft(token: string, draft: JoinDraft): void {
  drafts.set(token, draft);
}

export function clearJoinDraft(token: string): void {
  drafts.delete(token);
}
