"use client";

import { Copy, RotateCcw, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cancelSignatureHandoff, createSignatureHandoff, pollSignatureHandoff } from "@/lib/clubmgmt-api";
import { formatDisplayDateTime } from "@/lib/date-display";
import { handoffQrMarkup } from "@/lib/handoff-qr";
import { SIGNATURE_QR_QUERY, signatureBlobFromBase64, signaturePollDelay, signatureQrScreen } from "@/lib/signature-poll";

export function useSignatureQrScreen() {
  const [show, setShow] = useState(signatureQrScreen);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(SIGNATURE_QR_QUERY);
    const onChange = () => setShow(media.matches);
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);
  return show;
}

function luxembourgClock(value: Date): string {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Luxembourg",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(value);
  const pick = (type: Intl.DateTimeFormatPartTypes) => parts.find((part) => part.type === type)?.value ?? "00";
  const hour = pick("hour") === "24" ? "00" : pick("hour");
  return `${hour}:${pick("minute")}`;
}

const HARD_ERRORS = new Set([
  "handoff_expired",
  "handoff_used",
  "handoff_cancelled",
  "handoff_invalid",
  "handoff_unavailable",
  "rate_link",
  "rate_submit",
  "rules_missing",
  "fernet_missing",
  "name_required",
  "email_unverified",
]);

function handoffFailure(error: unknown): string {
  const coded = error as { code?: unknown; message?: unknown };
  const code = typeof coded?.code === "string" && coded.code ? coded.code : "";
  const message = error instanceof Error ? error.message : "";
  const detail = code || message;
  if (detail === "fernet_missing" || detail === "rules_missing") return detail;
  if (HARD_ERRORS.has(detail)) return detail;
  if (detail.startsWith("Server error") || detail.startsWith("Request failed")) return "handoff_server";
  return detail || "form_failed";
}

export function SignatureHandoffDesk({
  active,
  joinToken,
  proof,
  firstName,
  onPhoneSignature,
  onResign,
  onCancel,
  onTokenChange,
}: {
  active: boolean;
  joinToken: string;
  proof: string;
  firstName: string;
  onPhoneSignature: (blob: Blob, previewUrl: string) => void;
  onResign: () => void;
  onCancel: () => void;
  onTokenChange?: (value: string) => void;
}) {
  const t = useTranslations("Join");
  const locale = useLocale();
  const tokenRef = useRef("");
  const holdRef = useRef(false);
  const tokenChangeRef = useRef(onTokenChange);
  const publishToken = useCallback((value: string) => {
    tokenRef.current = value;
    tokenChangeRef.current?.(value);
  }, []);
  const phoneRef = useRef(onPhoneSignature);
  const [session, setSession] = useState<{ token: string; expires_at: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [arrived, setArrived] = useState(false);
  const [signedAt, setSignedAt] = useState<Date | null>(null);
  const [soft, setSoft] = useState("");
  const [hard, setHard] = useState("");
  const [round, setRound] = useState(0);
  const [stoppedCode, setStoppedCode] = useState(false);

  useEffect(() => {
    phoneRef.current = onPhoneSignature;
    tokenChangeRef.current = onTokenChange;
  }, [onPhoneSignature, onTokenChange]);

  useEffect(() => {
    if (!active) {
      holdRef.current = false;
    }
  }, [active]);

  useEffect(() => {
    if (!active || holdRef.current || tokenRef.current || !firstName.trim() || !proof) return;
    let live = true;
    void createSignatureHandoff(joinToken, proof, firstName.trim())
      .then((created) => {
        if (!live) return;
        publishToken(created.token);
        setHard("");
        setArrived(false);
        setWaiting(true);
        setSession(created);
      })
      .catch((error: unknown) => {
        if (!live) return;
        setHard(handoffFailure(error));
      });
    return () => {
      live = false;
    };
  }, [active, firstName, joinToken, proof, publishToken, round]);

  useEffect(() => {
    const handoff = session?.token;
    if (!handoff) return;
    let stopped = false;
    let failures = 0;
    const started = Date.now();
    let timer = 0;
    const tick = async () => {
      if (stopped) return;
      try {
        const result = await pollSignatureHandoff(joinToken, handoff, proof);
        if (stopped) return;
        failures = 0;
        setSoft("");
        if (result.status === "ready" && result.signature) {
          phoneRef.current(signatureBlobFromBase64(result.signature), `data:image/png;base64,${result.signature}`);
          setSignedAt((current) => current ?? new Date());
          setArrived(true);
          setWaiting(false);
          stopped = true;
          return;
        }
        if (result.status === "delivered") {
          setArrived(true);
          setWaiting(false);
          stopped = true;
          return;
        }
        setWaiting(true);
      } catch (error: unknown) {
        if (stopped) return;
        const detail = handoffFailure(error);
        if (HARD_ERRORS.has(detail) || detail === "handoff_server") {
          setHard(detail);
          setWaiting(false);
          stopped = true;
          return;
        }
        failures += 1;
        if (failures >= 3) setSoft("signStillTrying");
      }
      if (stopped) return;
      timer = window.setTimeout(() => {
        void tick();
      }, signaturePollDelay(Date.now() - started));
    };
    void tick();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [joinToken, proof, session?.token]);

  if (!active) return null;
  if (!session && !hard && !stoppedCode) return null;

  const link = session ? `${window.location.origin}/${locale}/join/sign/${session.token}` : "";
  let svg = "";
  if (link) {
    try {
      svg = handoffQrMarkup(link);
    } catch {
      svg = "";
    }
  }

  async function copyLink() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  function resign() {
    holdRef.current = false;
    publishToken("");
    setSession(null);
    setArrived(false);
    setSignedAt(null);
    setWaiting(false);
    setHard("");
    setSoft("");
    setCopied(false);
    setStoppedCode(false);
    onResign();
    setRound((value) => value + 1);
  }

  function cancel() {
    const current = tokenRef.current;
    holdRef.current = true;
    publishToken("");
    setSession(null);
    setArrived(false);
    setSignedAt(null);
    setWaiting(false);
    setSoft("");
    setCopied(false);
    setStoppedCode(true);
    onCancel();
    if (current) void cancelSignatureHandoff(joinToken, current, proof).catch(() => undefined);
  }

  if (arrived && signedAt) {
    return (
      <div className="flex min-w-0 flex-wrap items-center gap-2 border-t border-border pt-4">
        <p className="text-sm text-foreground">{t("signPhoneSigned", { time: luxembourgClock(signedAt) })}</p>
        <Button type="button" variant="outline" onClick={resign}>
          <RotateCcw aria-hidden />
          {t("signResign")}
        </Button>
        <Button type="button" variant="outline" onClick={cancel}>
          <X aria-hidden />
          {t("signCancelQr")}
        </Button>
      </div>
    );
  }

  return (
    <div className="grid min-w-0 gap-4 border-t border-border pt-4 md:grid-cols-[auto_minmax(0,1fr)]">
      {svg ? (
        <div
          className="inline-block max-w-full rounded-[var(--radius-card)] border border-border bg-card p-2"
          role="img"
          aria-label={t("signQrTitle")}
          dangerouslySetInnerHTML={{ __html: svg }}
        />
      ) : null}
      <div className="min-w-0 space-y-3">
      <h3 className="text-sm font-semibold text-foreground">{t("signQrTitle")}</h3>
      <p className="text-sm text-foreground">{t("signHereOrPhone")}</p>
      {link ? (
        <div className="space-y-2">
          <Input readOnly value={link} aria-label={t("signCopyLink")} onFocus={(event) => event.currentTarget.select()} />
          <Button type="button" variant="outline" onClick={() => void copyLink()}>
            <Copy aria-hidden />
            {copied ? t("signLinkCopied") : t("signCopyLink")}
          </Button>
        </div>
      ) : null}
      {session ? <p className="text-sm text-foreground">{formatDisplayDateTime(session.expires_at)}</p> : null}
      {waiting ? <p className="text-sm text-foreground">{t("signWaiting")}</p> : null}
      {soft ? <p className="text-sm text-foreground">{t("signStillTrying")}</p> : null}
      {arrived ? <p className="text-sm text-foreground">{t("signArrived")}</p> : null}
      {hard ? <p className="text-sm text-destructive">{t(hard as "handoff_expired")}</p> : null}
      {session || arrived || stoppedCode ? (
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" onClick={resign}>
            <RotateCcw aria-hidden />
            {t("signResign")}
          </Button>
          <Button type="button" variant="outline" onClick={cancel}>
            <X aria-hidden />
            {t("signCancelQr")}
          </Button>
        </div>
      ) : null}
      </div>
    </div>
  );
}
