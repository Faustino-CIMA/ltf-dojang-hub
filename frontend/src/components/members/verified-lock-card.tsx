"use client";

import Link from "next/link";
import { useState } from "react";
import { CircleCheck } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatDisplayDate } from "@/lib/date-display";

export function VerifiedLockCard({
  verifiedAt,
  backHref,
  onUnlock,
}: {
  verifiedAt: string | null;
  backHref: string;
  onUnlock?: (reason: string) => Promise<void>;
}) {
  const t = useTranslations("Verification");
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  function collapse() {
    setOpen(false);
    setReason("");
  }

  async function submit() {
    const trimmed = reason.trim();
    if (!onUnlock || !trimmed || busy) {
      return;
    }
    setBusy(true);
    try {
      await onUnlock(trimmed);
      collapse();
    } catch {
      // The caller shows the error. The form stays open so the reason can be sent again.
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <section
        className="space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-3"
        aria-labelledby="verified-lock-title"
        data-verified-card="true"
      >
        <div className="flex size-10 items-center justify-center rounded-full bg-[color-mix(in_oklab,var(--success)_16%,transparent)] text-success">
          <CircleCheck className="size-6" aria-hidden />
        </div>
        <div className="space-y-2">
          <h2 id="verified-lock-title" className="text-section text-foreground">
            {t("verifiedTitle")}
          </h2>
          <p className="text-sm text-foreground" role="status">
            {t("verifiedBody")}
          </p>
          {verifiedAt ? (
            <p className="text-sm text-muted">{t("verifiedOn", { date: formatDisplayDate(verifiedAt) })}</p>
          ) : null}
        </div>
        <Button className="w-full sm:w-auto" asChild>
          <Link href={backHref}>{t("back")}</Link>
        </Button>
      </section>
      {onUnlock && !open ? (
        <Button
          type="button"
          variant="link"
          className="!h-auto !min-h-0 justify-start !whitespace-normal px-0 py-1 text-left font-normal text-muted"
          aria-expanded={false}
          onClick={() => setOpen(true)}
        >
          {t("unlockAsk")}
        </Button>
      ) : null}
      {onUnlock && open ? (
        <div className="space-y-2">
          <Label htmlFor="unlock-reason">{t("unlockReason")}</Label>
          <Input
            id="unlock-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button type="button" variant="outline" onClick={() => void submit()} disabled={!reason.trim() || busy}>
              {t("unlockSubmit")}
            </Button>
            <Button type="button" variant="ghost" onClick={collapse}>
              {t("unlockCancel")}
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
