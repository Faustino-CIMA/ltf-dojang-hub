"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useTranslations } from "next-intl";

import { VerifiedBadge } from "@/components/members/verified-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PageNotice } from "@/components/ui/list-page-chrome";
import { Modal } from "@/components/ui/modal";
import { formatDisplayDate } from "@/lib/date-display";
import { getMemberVerification, markVerifiedWithoutCard, type VerificationState } from "@/lib/member-verification";

const ERROR_KEYS: Record<string, string> = {
  ssn_invalid: "markVerifiedInvalid",
  birth_mismatch: "markVerifiedBirth",
  health_card: "markVerifiedHealth",
  missing_number: "markVerifiedMissing",
  verified: "markVerifiedAlready",
  reason: "markVerifiedReasonRequired",
  reason_too_long: "markVerifiedReasonLong",
  not_allowed: "markVerifiedRefused",
};

export function ManualVerifyControl({
  memberId,
  canMark,
  onVerified,
}: {
  memberId: number;
  canMark: boolean;
  onVerified?: () => void;
}) {
  const t = useTranslations("Verification");
  const [state, setState] = useState<VerificationState | null>(null);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<"eu_staff" | "other">("eu_staff");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!canMark) {
      return;
    }
    let cancelled = false;
    getMemberVerification(memberId)
      .then((next) => {
        if (!cancelled) setState(next);
      })
      .catch(() => {
        if (!cancelled) setState(null);
      });
    return () => {
      cancelled = true;
    };
  }, [canMark, memberId]);

  if (!canMark || !state) {
    return null;
  }

  const manualReason = state.manual_reason || "";
  const reasonText = manualReason.startsWith("other:")
    ? manualReason.slice("other:".length).trim()
    : manualReason === "eu_staff"
      ? t("markVerifiedEu")
      : manualReason;

  if (state.verified) {
    if (state.method !== "manual") {
      return null;
    }
    return (
      <div className="space-y-1">
        <VerifiedBadge
          label={state.verified_at ? t("verifiedOn", { date: formatDisplayDate(state.verified_at) }) : t("badge")}
        />
        <p className="text-xs text-muted">{t("verifiedManually")}</p>
        {reasonText ? <p className="text-sm text-foreground">{reasonText}</p> : null}
      </div>
    );
  }

  const confirm = async () => {
    if (reason === "other" && !note.trim()) {
      setError(t("markVerifiedReasonRequired"));
      return;
    }
    setBusy(true);
    setError("");
    try {
      const next = await markVerifiedWithoutCard(memberId, reason, reason === "other" ? note.trim() : "");
      setState(next);
      setOpen(false);
      onVerified?.();
    } catch (caught) {
      const code = caught instanceof Error ? caught.message : "";
      const key = ERROR_KEYS[code];
      setError(key ? t(key) : t("markVerifiedFailed"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      {error && !open ? <PageNotice tone="danger">{error}</PageNotice> : null}
      <Button type="button" variant="outline" write onClick={() => { setReason("eu_staff"); setNote(""); setError(""); setOpen(true); }}>
        <ShieldCheck aria-hidden />
        {t("markVerified")}
      </Button>
      <Modal
        title={t("markVerifiedTitle")}
        description={t("markVerifiedBody")}
        isOpen={open}
        onClose={() => setOpen(false)}
      >
        <div className="space-y-3">
          {error ? <PageNotice tone="danger">{error}</PageNotice> : null}
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium text-foreground">{t("markVerifiedReason")}</legend>
            <label className="flex items-start gap-2 text-sm text-foreground">
              <input
                type="radio"
                name="manual-verify-reason"
                checked={reason === "eu_staff"}
                onChange={() => setReason("eu_staff")}
              />
              <span>{t("markVerifiedEu")}</span>
            </label>
            <label className="flex items-start gap-2 text-sm text-foreground">
              <input
                type="radio"
                name="manual-verify-reason"
                checked={reason === "other"}
                onChange={() => setReason("other")}
              />
              <span>{t("markVerifiedOther")}</span>
            </label>
          </fieldset>
          {reason === "other" ? (
            <div className="space-y-2">
              <Label htmlFor="manual-verify-note">{t("markVerifiedNote")}</Label>
              <Input
                id="manual-verify-note"
                value={note}
                maxLength={200}
                onChange={(event) => setNote(event.target.value)}
              />
            </div>
          ) : null}
          <div className="flex flex-wrap justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              {t("markVerifiedCancel")}
            </Button>
            <Button type="button" write disabled={busy} onClick={() => void confirm()}>
              <ShieldCheck aria-hidden />
              {t("markVerifiedConfirm")}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
