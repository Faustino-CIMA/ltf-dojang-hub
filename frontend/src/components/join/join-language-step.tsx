"use client";

import { useTranslations } from "next-intl";

import { LOCALES, localeName } from "@/components/language-switcher";

export function JoinLanguageStep({ onChoose }: { onChoose: (code: string) => void }) {
  const t = useTranslations("Join");
  const common = useTranslations("Common");
  return (
    <div className="w-full space-y-4">
      <h2 className="text-lg font-semibold text-foreground">{t("wizardLanguage")}</h2>
      <p className="max-w-6xl text-sm text-muted">{t("wizardLanguageBody")}</p>
      <div className="grid w-full max-w-6xl grid-cols-1 gap-3 sm:grid-cols-2">
        {LOCALES.map((code) => (
          <button
            key={code}
            type="button"
            onClick={() => onChoose(code)}
            className="min-h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-border bg-card px-4 text-left text-sm font-medium text-foreground hover:bg-secondary"
          >
            {localeName(code, common)}
          </button>
        ))}
      </div>
    </div>
  );
}
