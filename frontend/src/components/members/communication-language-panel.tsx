"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { PopoverSelect } from "@/components/ui/popover-select";
import { apiRequest } from "@/lib/api";
import { formatFullName } from "@/lib/person-name";

type Row = {
  id: number;
  last_name: string;
  first_name: string;
  communication_language: string;
};

export function CommunicationLanguagePanel() {
  const t = useTranslations("Member");
  const common = useTranslations("Common");
  const [rows, setRows] = useState<Row[]>([]);

  useEffect(() => {
    let cancelled = false;
    apiRequest<{ members: Row[] }>("/api/members/communication-languages/")
      .then((result) => {
        if (!cancelled) setRows(result.members);
      })
      .catch(() => {
        if (!cancelled) setRows([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function save(row: Row, value: string) {
    const language = value === "club" ? "" : value;
    const saved = await apiRequest<Row>(`/api/members/${row.id}/communication-language/`, {
      method: "PUT",
      body: JSON.stringify({ communication_language: language }),
    });
    setRows((current) => current.map((item) => (item.id === saved.id ? saved : item)));
  }

  if (rows.length === 0) return null;

  return (
    <section className="w-full max-w-6xl space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-4">
      <h2 className="text-section text-foreground">{t("communicationLanguage")}</h2>
      <p className="text-sm text-muted">{t("communicationLanguageHint")}</p>
      <div className="grid w-full gap-3 sm:grid-cols-2">
        {rows.map((row) => (
          <div key={row.id} className="space-y-2">
            {rows.length > 1 ? <p className="text-sm text-foreground">{formatFullName(row)}</p> : null}
            <PopoverSelect
              ariaLabel={t("communicationLanguage")}
              className="w-full"
              value={row.communication_language || "club"}
              onValueChange={(value) => void save(row, value)}
              options={[
                { value: "club", label: t("communicationLanguageClub") },
                { value: "en", label: common("languageEnglish") },
                { value: "fr", label: "Français" },
                { value: "de", label: "Deutsch" },
                { value: "lb", label: common("languageLux") },
              ]}
            />
          </div>
        ))}
      </div>
    </section>
  );
}
