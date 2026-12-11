"use client";

import { useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { LanguageSwitcher } from "@/components/language-switcher";
import { AdultJoinForm } from "@/components/join/adult-join-form";
import { ChildJoinForm } from "@/components/join/child-join-form";
import { clearJoinDraft, readJoinDraft, writeJoinDraft } from "@/components/join/join-draft";
import { EmptyState } from "@/components/club-admin/empty-state";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { API_URL } from "@/lib/api";
import { JOIN_RESUME_PROOF, confirmJoinCode, confirmJoinInvite, getJoinOverview, requestJoinCode, type JoinOverview } from "@/lib/clubmgmt-api";

const JOIN_ERRORS = [
  "rate_email",
  "rate_ip",
  "rate_submit",
  "rate_link",
  "code_invalid",
  "email_failed",
  "email_invalid",
  "invite_used",
  "invite_expired",
  "invite_revoked",
  "invite_off",
  "invite_bound",
] as const;

export function ClubJoinOverview({ token }: { token: string }) {
  const t = useTranslations("Join");
  const translate = useRef(t);
  const locale = useLocale();
  const [overview, setOverview] = useState<JoinOverview | null>(null);
  const [missing, setMissing] = useState(false);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [codeSent, setCodeSent] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [proof, setProof] = useState("");
  const [adultOpen, setAdultOpen] = useState(false);
  const [childOpen, setChildOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const [sentNote, setSentNote] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    translate.current = t;
  }, [t]);

  useEffect(() => {
    let cancelled = false;
    getJoinOverview(token)
      .then((row) => {
        if (cancelled) return;
        setOverview(row);
        if (row.resumed) {
          setEmail(row.bound_email || "");
          setProof(JOIN_RESUME_PROOF);
          setConfirmed(true);
          const draft = readJoinDraft(token);
          if (draft?.kind === "adult") setAdultOpen(true);
          if (draft?.kind === "child") setChildOpen(true);
        }
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        const detail = error instanceof Error ? error.message : "";
        if ((JOIN_ERRORS as readonly string[]).includes(detail)) {
          setNotice(translate.current(detail as (typeof JOIN_ERRORS)[number]));
        }
        setMissing(true);
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  function explain(error: unknown) {
    const detail = error instanceof Error ? error.message : "";
    if ((JOIN_ERRORS as readonly string[]).includes(detail)) {
      return t(detail as (typeof JOIN_ERRORS)[number]);
    }
    return t("email_failed");
  }

  if (missing) {
    return <EmptyState title={t("unavailableTitle")} description={notice || t("unavailableBody")} />;
  }
  if (!overview) {
    return <EmptyState title={t("loadingTitle")} description={t("loadingBody")} loading />;
  }
  if (confirmed && proof && adultOpen) {
    return (
      <article className="min-w-0 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="truncate text-section text-foreground">{overview.name}</h1>
            {overview.city ? <p className="text-sm text-muted">{overview.city}</p> : null}
          </div>
          <LanguageSwitcher compact />
        </div>
        <AdultJoinForm
          token={token}
          proof={proof}
          email={overview.bound_email || email}
          clubName={overview.name}
          onLeave={() => {
            clearJoinDraft(token);
            setAdultOpen(false);
          }}
        />
      </article>
    );
  }
  if (confirmed && proof && childOpen) {
    return (
      <article className="min-w-0 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h1 className="truncate text-section text-foreground">{overview.name}</h1>
            {overview.city ? <p className="text-sm text-muted">{overview.city}</p> : null}
          </div>
          <LanguageSwitcher compact />
        </div>
        <ChildJoinForm
          token={token}
          proof={proof}
          email={overview.bound_email || email}
          clubName={overview.name}
          onLeave={() => {
            clearJoinDraft(token);
            setChildOpen(false);
          }}
        />
      </article>
    );
  }

  return (
    <article className="space-y-3">
      <div className="flex items-start justify-between gap-3 rounded-[var(--radius-card)] border border-border bg-card p-3">
        <div className="min-w-0">
          {overview.logo_url ? (
            // The club logo is served by this site.
            // eslint-disable-next-line @next/next/no-img-element
            <img src={`${API_URL}${overview.logo_url}`} alt="" className="mb-3 h-12 w-auto" />
          ) : null}
          <h1 className="text-section text-foreground">{overview.name}</h1>
          {overview.city ? <p className="text-sm text-muted">{overview.city}</p> : null}
        </div>
        <LanguageSwitcher compact />
      </div>

      <div className="grid items-start gap-3 lg:grid-cols-2">
      <div className="space-y-3">
      {overview.fees.length > 0 || overview.license_fee ? (
        <section className="space-y-2 rounded-[var(--radius-card)] border border-border bg-card p-3">
          <h2 className="text-sm font-semibold text-foreground">{t("feesTitle")}</h2>
          <ul className="space-y-1 text-sm text-foreground">
            {overview.fees.map((fee) => {
              const invoices = fee.invoices ?? [fee.amount];
              return (
                <li key={fee.name}>
                  <p>{t("feeYearly", { name: fee.name, amount: fee.amount })}</p>
                  <p className="text-muted">
                    {t("feeInvoices", { count: fee.billings ?? invoices.length, amounts: invoices.map((amount) => `${amount} EUR`).join(", ") })}
                  </p>
                </li>
              );
            })}
            {overview.license_fee ? (
              <li>
                {t("licenseFee")} · {overview.license_fee.amount} EUR
              </li>
            ) : null}
          </ul>
        </section>
      ) : null}

      {overview.timetable.length > 0 ? (
        <section className="space-y-2 rounded-[var(--radius-card)] border border-border bg-card p-3">
          <h2 className="text-sm font-semibold text-foreground">{t("timetableTitle")}</h2>
          <ul className="space-y-2 text-sm text-foreground">
            {overview.timetable.map((row) => (
              <li key={`${row.weekday}-${row.start_time}-${row.name}`}>
                <p className="font-medium">
                  {t(`weekday${row.weekday}`)} · {row.start_time}–{row.end_time}
                </p>
                <p className="text-muted">
                  {row.name} · {t(`audience_${row.audience}`)}
                  {row.place ? ` · ${row.place}` : ""}
                </p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {overview.equipment_note ? (
        <section className="space-y-1 rounded-[var(--radius-card)] border border-border bg-card p-3">
          <h2 className="text-sm font-semibold text-foreground">{t("equipmentTitle")}</h2>
          <p className="whitespace-pre-wrap text-sm text-foreground">{overview.equipment_note}</p>
        </section>
      ) : null}

      </div>
      <div className="space-y-3">
      {overview.email || overview.website || overview.iban ? (
        <section className="space-y-1 rounded-[var(--radius-card)] border border-border bg-card p-3 text-sm text-foreground">
          <h2 className="font-semibold">{t("contactTitle")}</h2>
          {overview.email ? <p>{overview.email}</p> : null}
          {overview.website ? (
            <p>
              <a className="text-link" href={overview.website} target="_blank" rel="noreferrer">
                {overview.website}
              </a>
            </p>
          ) : null}
          {overview.iban ? (
            <p>
              {overview.iban}
              {overview.bank_name ? ` · ${overview.bank_name}` : ""}
            </p>
          ) : null}
        </section>
      ) : null}

      {overview.committee.length > 0 ? (
        <section className="space-y-1 rounded-[var(--radius-card)] border border-border bg-card p-3">
          <h2 className="text-sm font-semibold text-foreground">{t("committeeTitle")}</h2>
          <ul className="space-y-1 text-sm text-foreground">
            {overview.committee.map((row) => (
              <li key={`${row.role}-${row.name}`}>
                {row.title || t(`role_${row.role}`)} · {row.name}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {overview.coaches.length > 0 ? (
        <section className="space-y-1 rounded-[var(--radius-card)] border border-border bg-card p-3">
          <h2 className="text-sm font-semibold text-foreground">{t("coachesTitle")}</h2>
          <ul className="space-y-1 text-sm text-foreground">
            {overview.coaches.map((name) => (
              <li key={name}>{name}</li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-3">
        <h2 className="text-sm font-semibold text-foreground">{t("emailTitle")}</h2>
        {confirmed ? (
          <p className="text-sm text-foreground">{t("emailConfirmed")}</p>
        ) : overview.access === "invite" && overview.bound_email ? (
          <>
            <p className="text-sm text-muted">{t("inviteHint")}</p>
            <p className="text-sm font-medium text-foreground">{overview.bound_email}</p>
            {confirmed ? <p className="text-sm text-foreground">{t("emailConfirmed")}</p> : null}
            {notice && !missing ? <p className="text-sm text-destructive">{notice}</p> : null}
            <Button
              type="button"
              disabled={busy || confirmed}
              onClick={() => {
                setBusy(true);
                setNotice("");
                void confirmJoinInvite(token)
                  .then((result) => {
                    setProof(result.proof || "");
                    setConfirmed(true);
                  })
                  .catch((error: unknown) => setNotice(explain(error)))
                  .finally(() => setBusy(false));
              }}
            >
              {t("inviteConfirm")}
            </Button>
          </>
        ) : (
          <>
        <p className="text-sm text-muted">{t("emailHint")}</p>
        {confirmed ? <p className="text-sm text-foreground">{t("emailConfirmed")}</p> : null}
        {sentNote ? <p className="text-sm text-foreground">{sentNote}</p> : null}
        {notice && !missing ? <p className="text-sm text-destructive">{notice}</p> : null}
        <div className="space-y-2">
          <Label htmlFor="join-email">{t("emailLabel")}</Label>
          <Input id="join-email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} />
        </div>
        <Button
          type="button"
          disabled={busy}
          onClick={() => {
            setBusy(true);
            setNotice("");
            setSentNote("");
            void requestJoinCode(token, email, locale)
              .then(() => {
                setCodeSent(true);
                setSentNote(t("emailSent"));
              })
              .catch((error: unknown) => setNotice(explain(error)))
              .finally(() => setBusy(false));
          }}
        >
          {t("emailSend")}
        </Button>
        {codeSent ? (
          <div className="space-y-2">
            <Label htmlFor="join-code">{t("emailCode")}</Label>
            <Input id="join-code" inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} />
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => {
                setBusy(true);
                setNotice("");
                void confirmJoinCode(token, email, code)
                  .then((result) => {
                    setProof(result.proof || "");
                    setConfirmed(true);
                    setNotice("");
                  })
                  .catch((error: unknown) => setNotice(explain(error)))
                  .finally(() => setBusy(false));
              }}
            >
              {t("emailCheck")}
            </Button>
          </div>
        ) : null}
          </>
        )}
      </section>
      {confirmed && proof ? (
        <section className="space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-3">
          <h2 className="text-sm font-semibold text-foreground">{t("whoTitle")}</h2>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button
              type="button"
              onClick={() => {
                writeJoinDraft(token, { kind: "adult", step: "language" });
                setAdultOpen(true);
              }}
            >
              {t("adultChoice")}
            </Button>
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                writeJoinDraft(token, { kind: "child", step: "language" });
                setChildOpen(true);
              }}
            >
              {t("childChoice")}
            </Button>
          </div>
        </section>
      ) : null}
      </div>
      </div>
    </article>
  );
}
