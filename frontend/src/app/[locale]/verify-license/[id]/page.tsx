"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";

import { FormPanel } from "@/components/ui/list-page-chrome";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiRequest } from "@/lib/api";

type VerifyPayload = {
  valid: boolean;
  status: "valid" | "not_valid";
  year: number | null;
  license_type_name: string;
};

export default function VerifyLicensePage() {
  const t = useTranslations("VerifyLicense");
  const common = useTranslations("Common");
  const params = useParams();
  const licenseId = typeof params?.id === "string" ? params.id : "";
  const [payload, setPayload] = useState<VerifyPayload | null>(null);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!licenseId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    apiRequest<VerifyPayload>(`/api/public/verify-license/${encodeURIComponent(licenseId)}/`)
      .then(setPayload)
      .catch(() => setFailed(true))
      .finally(() => setLoading(false));
  }, [licenseId]);

  const status = payload?.valid ? "valid" : "not_valid";
  const tone = payload?.valid ? "success" : "danger";

  return (
    <main className="mx-auto w-full max-w-3xl px-[var(--page-padding-x)] py-[var(--page-padding-y)]">
      <h1 className="text-section text-foreground">{t("title")}</h1>
      <FormPanel className="mt-3">
        {loading ? <p className="text-sm text-muted">{common("loading")}</p> : null}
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
          </div>
        ) : null}
      </FormPanel>
    </main>
  );
}
