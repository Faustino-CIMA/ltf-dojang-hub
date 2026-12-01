"use client";

import { Check, Eraser } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { LanguageSwitcher } from "@/components/language-switcher";
import { SignaturePad } from "@/components/join/signature-pad";
import { Button } from "@/components/ui/button";
import { getSignatureHandoff, submitSignatureHandoff, type SignatureHandoffPage } from "@/lib/clubmgmt-api";

const HANDOFF_ERRORS = [
  "handoff_expired",
  "handoff_used",
  "handoff_cancelled",
  "handoff_invalid",
  "handoff_unavailable",
  "signature_missing",
  "file_too_large",
  "rate_submit",
  "rate_link",
  "form_failed",
] as const;

const PHONE_PAD_CLASS =
  "h-56 w-full max-w-full touch-none rounded-[var(--radius-form)] border border-border bg-surface text-foreground";

export function PhoneSignPage({ token }: { token: string }) {
  const t = useTranslations("Join");
  const locale = useLocale();
  const returnRef = useRef<HTMLParagraphElement>(null);
  const [phase, setPhase] = useState<"loading" | "ready" | "done" | "error">(token ? "loading" : "error");
  const [page, setPage] = useState<SignatureHandoffPage | null>(null);
  const [signature, setSignature] = useState<Blob | null>(null);
  const [padKey, setPadKey] = useState(0);
  const [notice, setNotice] = useState(token ? "" : "handoff_invalid");
  const [busy, setBusy] = useState(false);

  function explain(error: unknown) {
    const detail = error instanceof Error ? error.message : "";
    if (detail === "fernet_missing") return "handoff_unavailable";
    if ((HANDOFF_ERRORS as readonly string[]).includes(detail)) {
      return detail;
    }
    return "form_failed";
  }

  useEffect(() => {
    if (!token) return;
    let live = true;
    void getSignatureHandoff(token, locale)
      .then((loaded) => {
        if (!live) return;
        if (loaded.status !== "open") {
          setNotice("handoff_used");
          setPhase("error");
          return;
        }
        setPage(loaded);
        setNotice("");
        setPhase("ready");
      })
      .catch((error: unknown) => {
        if (!live) return;
        setNotice(explain(error));
        setPhase("error");
      });
    return () => {
      live = false;
    };
  }, [locale, token]);

  useEffect(() => {
    if (phase === "done") {
      returnRef.current?.focus();
    }
  }, [phase]);

  function send() {
    if (!signature) {
      setNotice("signature_missing");
      return;
    }
    setBusy(true);
    setNotice("");
    void submitSignatureHandoff(token, signature)
      .then(() => setPhase("done"))
      .catch((error: unknown) => setNotice(explain(error)))
      .finally(() => setBusy(false));
  }

  if (phase === "loading") {
    return <p className="text-sm text-muted">{t("loadingTitle")}</p>;
  }

  if (phase === "error") {
    return <p className="text-sm text-destructive">{t(notice as (typeof HANDOFF_ERRORS)[number])}</p>;
  }

  if (phase === "done" && page) {
    return (
      <section className="min-w-0 space-y-3">
        <h1 className="truncate text-section text-foreground">{page.club_name}</h1>
        <p className="text-sm text-foreground">{page.first_name}</p>
        <p ref={returnRef} tabIndex={-1} className="text-sm text-foreground outline-none">
          {t("signPhoneReturn")}
        </p>
      </section>
    );
  }

  if (!page) {
    return null;
  }

  return (
    <section className="min-w-0 space-y-4 pb-28">
      <div className="flex items-start justify-between gap-3">
        <h1 className="min-w-0 truncate text-section text-foreground">{page.club_name}</h1>
        <LanguageSwitcher compact />
      </div>
      <p className="text-sm text-foreground">{t("signPhoneLead", { club: page.club_name })}</p>
      <p className="text-base font-semibold text-foreground">{page.first_name}</p>
      <p className="text-sm text-foreground">{page.rules_sentence}</p>
      <SignaturePad key={padKey} className={PHONE_PAD_CLASS} onChange={setSignature} />
      {notice ? <p className="text-sm text-destructive">{t(notice as (typeof HANDOFF_ERRORS)[number])}</p> : null}
      <div className="sticky bottom-0 z-20 -mx-4 border-t border-border bg-card px-4 py-3 shadow-[var(--shadow-float)]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              setSignature(null);
              setPadKey((value) => value + 1);
              setNotice("");
            }}
          >
            <Eraser aria-hidden />
            {t("clearSignature")}
          </Button>
          <Button type="button" variant="primary" onClick={send} disabled={busy}>
            <Check aria-hidden />
            {t("signPhoneDone")}
          </Button>
        </div>
      </div>
    </section>
  );
}
