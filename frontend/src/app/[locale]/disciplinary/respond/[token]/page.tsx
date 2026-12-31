"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";

import { DisciplinaryRespondForm } from "@/components/disciplinary/disciplinary-respond-form";
import { getTokenDisciplinaryCase, type DisciplinaryCaseDetail } from "@/lib/disciplinary-api";

export default function DisciplinaryRespondPage() {
  const t = useTranslations("Disciplinary");
  const params = useParams();
  const token = typeof params?.token === "string" ? params.token : "";
  const [detail, setDetail] = useState<DisciplinaryCaseDetail | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (!token) {
      return;
    }
    getTokenDisciplinaryCase(token)
      .then(setDetail)
      .catch(() => setMissing(true));
  }, [token]);

  return (
    <main className="mx-auto w-full max-w-3xl px-[var(--page-padding-x)] py-[var(--page-padding-y)]">
      <h1 className="text-section text-foreground">{t("respondTitle")}</h1>
      {missing ? <p className="mt-3 text-sm text-muted">{t("respondMissing")}</p> : null}
      {detail ? (
        <div className="mt-3">
          <DisciplinaryRespondForm
            detail={detail}
            token={token}
            downloadPrefix={`/api/disciplinary/respond/${encodeURIComponent(token)}/documents`}
            onChanged={setDetail}
          />
        </div>
      ) : null}
    </main>
  );
}
