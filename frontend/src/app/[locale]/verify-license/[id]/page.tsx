"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";

import { FormPanel } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiRequest } from "@/lib/api";
import { formatDisplayDate } from "@/lib/date-display";

type VerifyPayload = {
  valid: boolean;
  status: "valid" | "suspended" | "revoked" | "expired" | "not_valid";
  year: number | null;
  license_type_name: string;
  start_date: string | null;
  end_date: string | null;
};

export default function VerifyLicensePage() {
  const t = useTranslations("VerifyLicense");
  const params = useParams();
  const licenseId = typeof params?.id === "string" ? params.id : "";
  const [payload, setPayload] = useState<VerifyPayload | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!licenseId) {
      return;
    }
    apiRequest<VerifyPayload>(`/api/public/verify-license/${encodeURIComponent(licenseId)}/`)
      .then(setPayload)
      .catch(() => setFailed(true));
  }, [licenseId]);

  const status = payload?.status ?? "not_valid";
  const tone = payload?.valid ? "success" : "danger";

  return (
    <main className="mx-auto w-full max-w-3xl px-[var(--page-padding-x)] py-[var(--page-padding-y)]">
      <h1 className="text-section text-foreground">{t("title")}</h1>
      <FormPanel className="mt-3">
        {failed ? <p className="text-sm text-muted">{t("unavailable")}</p> : null}
        {payload ? (
          <div className="space-y-2">
            <StatusBadge label={t(`status_${status}`)} tone={tone} />
            {payload.license_type_name ? (
              <p className="text-sm text-foreground">
                {payload.license_type_name}
                {payload.year ? ` ${payload.year}` : ""}
              </p>
            ) : null}
            {payload.start_date || payload.end_date ? (
              <p className="text-sm text-muted">
                {t("dates", {
                  start: formatDisplayDate(payload.start_date),
                  end: formatDisplayDate(payload.end_date),
                })}
              </p>
            ) : null}
          </div>
        ) : null}
      </FormPanel>
    </main>
  );
}
