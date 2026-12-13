"use client";

import Image from "next/image";
import type { ReactNode } from "react";
import { useTranslations } from "next-intl";

import { AttentionRow, type ActionQueueSeverity } from "@/components/club-admin/action-queue";
import { ActionNotices } from "@/components/ui/list-page-chrome";

export type WelcomeTile = {
  id: string;
  label: string;
  value: string;
  unit: string;
  hint?: string;
};

export type WelcomeAttention = {
  id: string;
  label: string;
  detail?: string;
  note?: string;
  href: string;
  severity: ActionQueueSeverity;
};

type WelcomeOverviewProps = {
  eyebrow: string;
  firstName: string;
  dateLabel: string;
  tiles: WelcomeTile[];
  attention: WelcomeAttention[];
  isLoading: boolean;
  errorMessage: string | null;
  onDismissError: () => void;
  footer?: ReactNode;
};

export function WelcomeOverview({
  eyebrow,
  firstName,
  dateLabel,
  tiles,
  attention,
  isLoading,
  errorMessage,
  onDismissError,
  footer,
}: WelcomeOverviewProps) {
  const t = useTranslations("Home");
  const common = useTranslations("Common");

  return (
    <div className="space-y-4">
      <ActionNotices error={errorMessage} onDismiss={onDismissError} />
      <section className="welcome-hero grid items-end gap-2 bg-transparent sm:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="min-w-0">
          {eyebrow ? (
            <p className="brand-eyebrow">
              <span>{eyebrow}</span>
            </p>
          ) : null}
          <h1 className="brand-headline brand-slogan mt-4 text-foreground">
            {t("welcomeLead")}{" "}
            <span className="text-link">{firstName}.</span>
          </h1>
          {dateLabel ? <p className="mt-4 text-sm text-muted">{dateLabel}</p> : null}
        </div>
        <div className="welcome-art relative h-52 w-full sm:h-56">
          <Image
            src="/brand/kick-roundhouse.jpg"
            alt=""
            fill
            priority
            sizes="(max-width: 640px) 100vw, 18rem"
            className="welcome-art-on-dark object-contain object-right"
          />
          <Image
            src="/brand/kick-roundhouse-ink.webp"
            alt=""
            fill
            sizes="(max-width: 640px) 100vw, 18rem"
            className="welcome-art-on-light object-contain object-right"
          />
        </div>
      </section>

      {isLoading ? (
        <p className="text-sm text-muted">{common("loadingLabel")}</p>
      ) : (
        <>
          {tiles.length > 0 ? (
            <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {tiles.map((tile) => (
                <article key={tile.id} className="rounded-[var(--radius-card)] border border-border bg-surface p-4">
                  <h2 className="text-sm font-medium text-muted">{tile.label}</h2>
                  <p className="mt-2 font-display text-5xl tracking-wide text-foreground">{tile.value}</p>
                  <p className="text-sm text-muted">{tile.unit}</p>
                  {tile.hint ? <p className="mt-3 text-sm text-foreground">{tile.hint}</p> : null}
                </article>
              ))}
            </section>
          ) : null}

          <section className="app-panel space-y-3 p-3">
            <h2 className="text-section text-foreground">{t("welcomeAttention")}</h2>
            {attention.length === 0 ? (
              <p className="text-sm text-muted">{t("welcomeAllClear")}</p>
            ) : (
              <div className="space-y-2">
                {attention.map((item) => (
                  <AttentionRow
                    key={item.id}
                    label={item.label}
                    detail={item.detail}
                    note={item.note}
                    href={item.href}
                    actionLabel={t("welcomeOpen")}
                    severity={item.severity}
                  />
                ))}
              </div>
            )}
            {footer}
          </section>
        </>
      )}
    </div>
  );
}

export function formatWelcomeDate(locale: string, value: Date = new Date()) {
  const tag = locale === "lb" ? "de-LU" : locale === "en" ? "en-GB" : locale;
  return new Intl.DateTimeFormat(tag, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(value);
}

export function formatWelcomeShortDate(locale: string, isoDate: string) {
  const parsed = parseIsoDate(isoDate);
  if (!parsed) {
    return isoDate;
  }
  const tag = locale === "lb" ? "de-LU" : locale === "en" ? "en-GB" : locale;
  return new Intl.DateTimeFormat(tag, { day: "numeric", month: "short" }).format(parsed);
}

export function parseIsoDate(value: string) {
  const [year, month, day] = value.slice(0, 10).split("-").map(Number);
  if (!year || !month || !day) {
    return null;
  }
  return new Date(year, month - 1, day);
}
