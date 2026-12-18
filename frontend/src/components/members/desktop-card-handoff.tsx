"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Pencil } from "lucide-react";
import { useTranslations } from "next-intl";

import { VerifiedLockCard } from "@/components/members/verified-lock-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ActionNotices } from "@/components/ui/list-page-chrome";
import { HANDOFF_QR_MAX_PX, handoffQrMarkup } from "@/lib/handoff-qr";
import {
  cancelMemberChallenge,
  cardCheckPath,
  createMemberChallenge,
  getMemberVerification,
  unlockMemberCard,
} from "@/lib/member-verification";

type Phase = "loading" | "waiting" | "verified" | "expired" | "no-number" | "failed" | "fallback";

export function DesktopCardHandoff({
  memberId,
  locale,
  backHref,
}: {
  memberId: number;
  locale: string;
  backHref: string;
}) {
  const t = useTranslations("Verification");
  const tRef = useRef(t);
  useEffect(() => {
    tRef.current = t;
  }, [t]);
  const tokenRef = useRef("");
  const [svg, setSvg] = useState("");
  const [link, setLink] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [copied, setCopied] = useState(false);
  const [phase, setPhase] = useState<Phase>("loading");
  const [verifiedAt, setVerifiedAt] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);

  const start = useCallback(async () => {
    setPhase("loading");
    setRequestError(null);
    setCopied(false);
    setSvg("");
    const state = await getMemberVerification(memberId);
    if (state.verified) {
      setVerifiedAt(state.verified_at);
      setPhase("verified");
      return;
    }
    if (!state.has_number) {
      setPhase("no-number");
      return;
    }
    const previous = tokenRef.current;
    tokenRef.current = "";
    if (previous) {
      await cancelMemberChallenge(memberId, previous).catch(() => undefined);
    }
    const created = await createMemberChallenge(memberId);
    tokenRef.current = created.token;
    const url = `${window.location.origin}${cardCheckPath(locale, created.token)}`;
    setLink(url);
    setExpiresAt(created.expires_at);
    try {
      setSvg(handoffQrMarkup(url));
      setPhase("waiting");
    } catch {
      setPhase("fallback");
    }
  }, [locale, memberId]);

  // A new translator must not cancel a code the phone may already be using.
  useEffect(() => {
    let live = true;
    const timer = window.setTimeout(() => {
      start().catch(() => {
        if (live) {
          setRequestError(tRef.current("requestFailed"));
          setPhase("failed");
        }
      });
    }, 0);
    return () => {
      live = false;
      window.clearTimeout(timer);
      const current = tokenRef.current;
      tokenRef.current = "";
      if (current) {
        void cancelMemberChallenge(memberId, current).catch(() => undefined);
      }
    };
  }, [memberId, start]);

  useEffect(() => {
    if (phase !== "waiting" && phase !== "fallback") {
      return;
    }
    const look = () => {
      void getMemberVerification(memberId)
        .then((state) => {
          if (state.verified) {
            tokenRef.current = "";
            setPhase("verified");
          } else if (!state.challenge_open) {
            setPhase("expired");
          }
        })
        .catch(() => undefined);
    };
    look();
    const timer = window.setInterval(look, 3000);
    return () => window.clearInterval(timer);
  }, [memberId, phase]);

  const expiry = expiresAt
    ? t("qrExpires", {
        time: new Date(expiresAt).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" }),
      })
    : "";

  async function unlock(trimmed: string) {
    setRequestError(null);
    try {
      await unlockMemberCard(memberId, trimmed);
      await start();
    } catch (error) {
      setRequestError(t("requestFailed"));
      throw error;
    }
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="space-y-3">
      {phase === "verified" ? null : (
        <Button variant="outline" size="sm" asChild>
          <Link href={backHref}>{t("back")}</Link>
        </Button>
      )}
      <ActionNotices
        error={requestError}
        onDismiss={() => setRequestError(null)}
        dismissLabel={t("dismiss")}
        placement="inline"
      />
      {phase === "waiting" || phase === "fallback" || phase === "expired" || phase === "failed" ? (
        <>
          <h2 className="text-section text-foreground">{t("qrTitle")}</h2>
          <p className="text-sm text-muted">{t("qrHint")}</p>
        </>
      ) : null}
      {phase === "loading" ? <p className="text-sm text-muted">{t("reading")}</p> : null}
      {phase === "no-number" ? (
        <div className="space-y-3">
          <p className="text-sm text-warning">{t("noNumber")}</p>
          <Button variant="outline" asChild>
            <Link href={`${backHref}?edit=1&focus=ssn`}>
              <Pencil aria-hidden />
              {t("enterNumber")}
            </Link>
          </Button>
        </div>
      ) : null}
      {phase === "waiting" && svg ? (
        <div className="space-y-3">
          <div
            className="inline-block max-w-full rounded-md border border-border bg-[var(--brand-on-ink)] text-[var(--brand-ink)]"
            data-handoff-qr={HANDOFF_QR_MAX_PX}
            dangerouslySetInnerHTML={{ __html: svg }}
          />
          {expiry ? <p className="text-sm text-foreground">{expiry}</p> : null}
          <p className="text-sm text-foreground">{t("qrWaiting")}</p>
        </div>
      ) : null}
      {phase === "fallback" && link ? (
        <div className="space-y-3">
          <p className="text-sm text-warning">{t("qrFallback")}</p>
          {expiry ? <p className="text-sm text-foreground">{expiry}</p> : null}
          <Input readOnly value={link} aria-label={t("qrFallback")} onFocus={(event) => event.currentTarget.select()} />
          <Button type="button" variant="outline" onClick={() => void copyLink()}>
            {copied ? t("qrCopied") : t("qrCopy")}
          </Button>
        </div>
      ) : null}
      {phase === "verified" ? (
        <VerifiedLockCard verifiedAt={verifiedAt} backHref={backHref} onUnlock={unlock} />
      ) : null}
      {phase === "expired" ? <p className="text-sm text-destructive">{t("qrExpired")}</p> : null}
      {phase === "expired" || phase === "failed" || phase === "fallback" ? (
        <Button type="button" onClick={() => void start().catch(() => setPhase("failed"))}>
          {t("startAgain")}
        </Button>
      ) : null}
    </div>
  );
}
