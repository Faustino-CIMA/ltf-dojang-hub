"use client";

import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { RequiredAsterisk } from "@/components/join/field-label";
import { publicationLawLinks } from "@/components/join/publication-law";

export const PUBLICATION_FIELDS = ["publish_social", "publish_webpage", "publish_print"] as const;

const CHANNELS = [
  ["publish_social", "publishSocial"],
  ["publish_webpage", "publishWebpage"],
  ["publish_print", "publishPrint"],
] as const;

export function publicationComplete(publication: Record<string, boolean>): boolean {
  return PUBLICATION_FIELDS.every((field) => publication[field] === true || publication[field] === false);
}

export function publicationBody(publication: Record<string, boolean>) {
  return {
    publish_social: publication.publish_social === true,
    publish_webpage: publication.publish_webpage === true,
    publish_print: publication.publish_print === true,
  };
}

export function PublicationChoices({
  publication,
  onPublication,
  forChild = false,
  idPrefix = "publication",
}: {
  publication: Record<string, boolean>;
  onPublication: (value: Record<string, boolean>) => void;
  forChild?: boolean;
  idPrefix?: string;
}) {
  const t = useTranslations("Join");
  const locale = useLocale();
  const [open, setOpen] = useState(false);
  const links = publicationLawLinks(locale);

  return (
    <div className="space-y-3">
      <h3 className="text-sm font-semibold text-foreground">
        {t("publicationTitle")}
        <RequiredAsterisk />
      </h3>
      <p className="text-sm text-foreground">{forChild ? t("publicationSummaryChild") : t("publicationSummary")}</p>
      {CHANNELS.map(([field, key]) => (
        <fieldset key={field} className="space-y-2">
          <legend className="text-sm text-foreground">
            {t(key)}
            <RequiredAsterisk />
          </legend>
          <div className="flex flex-wrap gap-2">
            <label className="inline-flex items-center gap-2 rounded-[var(--radius-card)] border border-border bg-card px-3 py-2 text-sm text-foreground">
              <input
                type="radio"
                name={`${idPrefix}-${field}`}
                value="agree"
                checked={publication[field] === true}
                onChange={() => onPublication({ ...publication, [field]: true })}
              />
              {t("publicationAgree")}
            </label>
            <label className="inline-flex items-center gap-2 rounded-[var(--radius-card)] border border-border bg-card px-3 py-2 text-sm text-foreground">
              <input
                type="radio"
                name={`${idPrefix}-${field}`}
                value="decline"
                checked={publication[field] === false}
                onChange={() => onPublication({ ...publication, [field]: false })}
              />
              {t("publicationDecline")}
            </label>
          </div>
        </fieldset>
      ))}
      <div>
        <button type="button" className="text-sm text-foreground underline" aria-expanded={open} onClick={() => setOpen((current) => !current)}>
          {t("publicationMore")}
        </button>
        {open ? (
          <div className="mt-2 space-y-2 text-sm text-foreground">
            <p>{t("publicationDetails")}</p>
            <p className="flex flex-wrap gap-3">
              {links.map((link) => (
                <a key={link.href} href={link.href} target="_blank" rel="noreferrer">
                  {t(link.labelKey)}
                </a>
              ))}
            </p>
          </div>
        ) : null}
      </div>
    </div>
  );
}
