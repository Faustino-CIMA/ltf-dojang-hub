"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { ImageIcon, Mail } from "lucide-react";

import { InfoHint } from "@/components/ui/info-hint";
import { Button } from "@/components/ui/button";
import { SidePanel } from "@/components/ui/side-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { API_URL, apiRequest } from "@/lib/api";
import { getToken } from "@/lib/auth";
import { readActiveDeskHeader } from "@/lib/active-desk";
import { useDeskLiveRefresh } from "@/lib/desk-live-refresh";
import { financeQueueLabelKey } from "@/lib/overview-attention";
import { getClubDisciplinaryAccess } from "@/lib/disciplinary-api";
import { reviewShowsSkippedFaceCheck } from "@/lib/face-check";
import { memberPhotoAspectRatio } from "@/lib/member-photo-frame";

type ReviewDetail = {
  id: number;
  first_name: string;
  last_name: string;
  current_url: string;
  pending_url: string;
  face_check?: string;
};

type AdminNotice = {
  id: number | string;
  kind: string;
  member_id: number | null;
  name: string;
  club_id: number | null;
  key?: string;
  count?: number;
  year?: number;
  severity?: "info" | "warning" | "critical";
  href?: string;
  reason?: string;
  module_id?: string;
  invoice_number?: string;
  amount?: string;
  currency?: string;
  club_name?: string;
};

const FINANCE_KINDS = new Set(["finance_attention"]);

function clubNoticeDetail(reason: string, t: (key: string) => string): string {
  const [status, dates] = reason.split("|");
  const statusKey = status ? `status_${status}` : "";
  const label = statusKey ? t(statusKey) : "";
  const shownStatus = label && label !== statusKey ? label : status;
  const shownDates = (dates || "")
    .split(", ")
    .map((part) => (part === "until_lifted" ? t("banUntilLifted") : part))
    .filter(Boolean)
    .join(", ");
  return [shownStatus, shownDates].filter(Boolean).join(" · ");
}

async function loadProtectedImage(url: string): Promise<string> {
  if (!url) return "";
  const token = getToken();
  const desk = readActiveDeskHeader();
  const response = await fetch(url.startsWith("http") ? url : `${API_URL}${url}`, {
    headers: {
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...(desk ? { "X-Desk": desk } : {}),
    },
  });
  if (!response.ok) return "";
  return URL.createObjectURL(await response.blob());
}

export function PhotoReviewMark({ label, onOpen }: { label: string; onOpen?: () => void }) {
  const badge = <StatusBadge label={label} tone="warning" />;
  if (!onOpen) return badge;
  return (
    <button
      type="button"
      className="inline-flex"
      onClick={(event) => {
        event.stopPropagation();
        onOpen();
      }}
    >
      {badge}
    </button>
  );
}

export function PictureReviewPanel({
  open,
  memberId,
  namespace,
  onClose,
  onDecided,
}: {
  open: boolean;
  memberId: number | null;
  namespace: "ClubAdmin" | "LtfAdmin";
  onClose: () => void;
  onDecided: () => void;
}) {
  const t = useTranslations(namespace);
  const common = useTranslations("Common");
  const locale = useLocale();
  const [detail, setDetail] = useState<ReviewDetail | null>(null);
  const [currentSrc, setCurrentSrc] = useState("");
  const [pendingSrc, setPendingSrc] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open || memberId == null) return;
    let cancelled = false;
    const urls: string[] = [];
    setReason("");
    apiRequest<ReviewDetail>(`/api/members/${memberId}/picture-review/`)
      .then(async (row) => {
        if (cancelled) return;
        setDetail(row);
        const [current, pending] = await Promise.all([
          loadProtectedImage(row.current_url),
          loadProtectedImage(row.pending_url),
        ]);
        if (cancelled) {
          if (current) URL.revokeObjectURL(current);
          if (pending) URL.revokeObjectURL(pending);
          return;
        }
        if (current) urls.push(current);
        if (pending) urls.push(pending);
        setCurrentSrc(current);
        setPendingSrc(pending);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      });
    return () => {
      cancelled = true;
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [open, memberId]);

  const decide = async (decision: "approve" | "reject") => {
    if (memberId == null || busy) return;
    setBusy(true);
    try {
      await apiRequest(`/api/members/${memberId}/picture-review/`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          reason: decision === "reject" ? reason.trim() : "",
          locale,
        }),
      });
      onDecided();
      onClose();
    } finally {
      setBusy(false);
    }
  };

  return (
    <SidePanel
      open={open}
      wide
      title={t("pictureReviewTitle")}
      closeLabel={common("modalClose")}
      onClose={onClose}
    >
      <div className="mb-3 flex items-start gap-2">
        <p className="text-sm text-muted">{t("pictureReviewHint")}</p>
        <InfoHint size="compact" ariaLabel={common("aboutTitle", { title: t("pictureReviewTitle") })}>
          {t("pictureReviewHint")}
        </InfoHint>
      </div>
      {detail ? (
        <p className="mb-3 text-sm text-foreground">
          {detail.last_name} {detail.first_name}
        </p>
      ) : null}
      {detail && reviewShowsSkippedFaceCheck(detail.face_check) ? (
        <p className="mb-3 text-sm text-muted">{t("pictureReviewFaceCheckSkipped")}</p>
      ) : null}
      <div className="grid grid-cols-2 gap-3">
        <figure className="space-y-1">
          <figcaption className="text-sm text-muted">{t("pictureReviewCurrent")}</figcaption>
          <div
            className="mx-auto w-full max-w-56 overflow-hidden rounded-[var(--radius-card)] border border-border bg-secondary"
            style={{ aspectRatio: memberPhotoAspectRatio }}
          >
            {currentSrc ? (
              <img src={currentSrc} alt={t("pictureReviewCurrent")} className="h-full w-full object-contain" />
            ) : (
              <p className="p-2 text-sm text-muted">{t("pictureReviewNoPhoto")}</p>
            )}
          </div>
        </figure>
        <figure className="space-y-1">
          <figcaption className="text-sm text-muted">{t("pictureReviewNew")}</figcaption>
          <div
            className="mx-auto w-full max-w-56 overflow-hidden rounded-[var(--radius-card)] border border-border bg-secondary"
            style={{ aspectRatio: memberPhotoAspectRatio }}
          >
            {pendingSrc ? (
              <img src={pendingSrc} alt={t("pictureReviewNew")} className="h-full w-full object-contain" />
            ) : (
              <p className="p-2 text-sm text-muted">{t("pictureReviewNoPhoto")}</p>
            )}
          </div>
        </figure>
      </div>
      <label className="mt-3 block space-y-1">
        <span className="flex items-center gap-2 text-sm text-foreground">
          {t("pictureReviewReason")}
          <InfoHint size="compact" ariaLabel={common("aboutTitle", { title: t("pictureReviewReason") })}>
            {t("pictureReviewReasonHint")}
          </InfoHint>
        </span>
        <textarea
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          className="min-h-20 w-full rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 py-2 text-sm text-foreground"
        />
      </label>
      <div className="mt-4 flex gap-2">
        <Button type="button" write disabled={busy} onClick={() => void decide("approve")}>
          {t("pictureReviewApprove")}
        </Button>
        <Button type="button" write variant="outline" disabled={busy} onClick={() => void decide("reject")}>
          {t("pictureReviewReject")}
        </Button>
      </div>
    </SidePanel>
  );
}

export function AdminNoticeBell({
  namespace = "ClubAdmin",
  audience = "admin",
}: {
  namespace?: "ClubAdmin" | "LtfAdmin";
  audience?: "admin" | "member" | "finance";
}) {
  const common = useTranslations("Common");
  const finance = useTranslations("LtfFinance");
  const locale = useLocale();
  const router = useRouter();
  const [rows, setRows] = useState<AdminNotice[]>([]);
  const [listOpen, setListOpen] = useState(false);
  const [memberId, setMemberId] = useState<number | null>(null);
  const [canReadClubCases, setCanReadClubCases] = useState(false);
  const disciplinary = useTranslations("Disciplinary");

  const load = useCallback(() => {
    apiRequest<AdminNotice[]>("/api/notices/")
      .then((items) =>
        setRows(
          items.filter((item) => {
            if (audience === "member") {
              return (
                item.kind === "picture_rejected" ||
                item.kind === "medico_exam" ||
                item.kind === "disciplinary_subject"
              );
            }
            if (audience === "finance") {
              return FINANCE_KINDS.has(item.kind);
            }
            if (namespace === "LtfAdmin") {
              return (
                item.kind === "picture_review" ||
                item.kind === "medico_reminder" ||
                item.kind === "license_cancellation_approved" ||
                item.kind === "license_cancellation_declined" ||
                item.kind === "disciplinary_review"
              );
            }
            return (
              item.kind === "picture_review" ||
              item.kind === "medico_reminder" ||
              item.kind === "fee_reminder" ||
              item.kind === "module_switched_off" ||
              item.kind === "license_cancellation_approved" ||
              item.kind === "license_cancellation_declined" ||
              item.kind === "disciplinary_club"
            );
          }),
        ),
      )
      .catch(() => setRows([]));
  }, [audience, namespace]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (namespace === "LtfAdmin" || audience === "member" || audience === "finance") {
      setCanReadClubCases(false);
      return;
    }
    getClubDisciplinaryAccess()
      .then((access) => setCanReadClubCases(Boolean(access.can_read_cases)))
      .catch(() => setCanReadClubCases(false));
  }, [audience, namespace]);

  useEffect(() => {
    if (listOpen) {
      load();
    }
  }, [listOpen, load]);

  useEffect(() => {
    const refresh = () => load();
    window.addEventListener("desk-changed", refresh);
    return () => window.removeEventListener("desk-changed", refresh);
  }, [load]);

  useDeskLiveRefresh(load, { enabled: audience !== "member" });

  const badgeTone = rows.some((row) => row.severity === "critical")
    ? "badge-danger"
    : rows.some((row) => row.severity === "warning") || audience !== "finance"
      ? "badge-warning"
      : "badge-info";

  return (
    <>
      <Button type="button" variant="outline" size="icon" className="relative" aria-label={common("noticesLabel")} onClick={() => setListOpen(true)}>
        <Mail aria-hidden />
        {rows.length > 0 ? (
          <span className={`${badgeTone} absolute -right-1 -top-1 inline-flex h-5 min-w-5 items-center justify-center rounded-full px-1 text-xs`}>
            {rows.length}
          </span>
        ) : null}
      </Button>
      <SidePanel open={listOpen} title={common("noticesLabel")} closeLabel={common("modalClose")} onClose={() => setListOpen(false)}>
        {rows.length === 0 ? <p className="text-sm text-muted">{common("noticesEmpty")}</p> : null}
        <ul className="space-y-2">
          {rows.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                className="flex w-full items-center gap-2 overflow-hidden rounded-[var(--radius-card)] border border-border px-3 py-2 text-left text-sm text-foreground"
                onClick={() => {
                  if (row.kind === "finance_attention" && row.href) {
                    setListOpen(false);
                    router.push(`/${locale}${row.href}`);
                    return;
                  }
                  if (
                    row.kind === "license_cancellation_approved" ||
                    row.kind === "license_cancellation_declined"
                  ) {
                    setListOpen(false);
                    router.push(
                      namespace === "LtfAdmin"
                        ? `/${locale}/dashboard/ltf/licenses`
                        : `/${locale}/dashboard/club/licenses`,
                    );
                    return;
                  }
                  if (row.kind === "medico_reminder") {
                    setListOpen(false);
                    router.push(
                      namespace === "LtfAdmin"
                        ? `/${locale}/dashboard/ltf/members`
                        : `/${locale}/dashboard/club/medico-reminders?club=${row.club_id ?? ""}`,
                    );
                    return;
                  }
                  if (row.kind === "fee_reminder") {
                    setListOpen(false);
                    router.push(`/${locale}/dashboard/club/billing`);
                    return;
                  }
                  if (row.kind === "module_switched_off") {
                    setListOpen(false);
                    router.push(`/${locale}/dashboard/club/modules`);
                    return;
                  }
                  if (row.kind === "disciplinary_review") {
                    setListOpen(false);
                    router.push(
                      namespace === "LtfAdmin"
                        ? `/${locale}/dashboard/ltf/disciplinary`
                        : `/${locale}/dashboard/disciplinary`,
                    );
                    return;
                  }
                  if (row.kind === "disciplinary_club") {
                    setListOpen(false);
                    router.push(
                      canReadClubCases
                        ? `/${locale}/dashboard/club/disciplinary`
                        : `/${locale}/dashboard/club/licenses`,
                    );
                    return;
                  }
                  if (row.kind === "disciplinary_subject") {
                    setListOpen(false);
                    router.push(`/${locale}/dashboard/member/disciplinary`);
                    return;
                  }
                  if (row.kind === "medico_exam") {
                    window.open(
                      locale === "de"
                        ? "https://guichet.public.lu/de/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html"
                        : locale === "en"
                          ? "https://guichet.public.lu/en/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html"
                          : "https://guichet.public.lu/fr/citoyens/loisirs/activites-sportives/pratique-activite-sportive/controle-medico-sportif.html",
                      "_blank",
                      "noopener",
                    );
                    return;
                  }
                  if (audience === "member") {
                    setListOpen(false);
                    router.push(`/${locale}/dashboard/member/photo`);
                    return;
                  }
                  setMemberId(row.member_id);
                }}
              >
                {row.kind === "finance_attention" ? (
                  <span
                    aria-hidden
                    className={`h-8 w-1 shrink-0 rounded-full ${
                      row.severity === "critical" ? "bg-destructive" : row.severity === "warning" ? "bg-warning" : "bg-link"
                    }`}
                  />
                ) : (
                  <ImageIcon aria-hidden className="size-4 text-muted" />
                )}
                {row.kind === "finance_attention"
                  ? row.key === "scheduled_licenses"
                    ? finance("scheduledLicensesLine", { count: row.count ?? 0, year: row.year ?? "" })
                    : row.key === "license_cancellation"
                      ? finance("noticeLicenseCancellation", {
                          invoice: row.invoice_number ?? "",
                          count: row.count ?? 0,
                          amount: `${row.amount ?? ""} ${row.currency ?? ""}`.trim(),
                        })
                      : finance(financeQueueLabelKey(row.key ?? ""), { count: row.count ?? 0 })
                  : row.kind === "module_switched_off"
                  ? common("noticeModuleSwitchedOff", { reason: row.reason ?? "" })
                  : row.kind === "license_cancellation_approved"
                  ? common("noticeCancellationApproved", { detail: row.reason ?? "" })
                  : row.kind === "license_cancellation_declined"
                  ? common("noticeCancellationDeclined", { detail: row.reason ?? "" })
                  : row.kind === "fee_reminder"
                  ? common("noticeFeeReminder")
                  : row.kind === "medico_reminder"
                  ? common("noticeMedicoReminder")
                  : row.kind === "disciplinary_review"
                  ? common("noticeDisciplinaryReview")
                  : row.kind === "disciplinary_club"
                  ? common("noticeDisciplinaryClub", { detail: clubNoticeDetail(row.reason ?? "", disciplinary) })
                  : row.kind === "disciplinary_subject"
                  ? common("noticeDisciplinarySubject")
                  : row.kind === "medico_exam"
                  ? common("noticeMedicoExam")
                  : audience === "member"
                    ? common("noticePictureRejected")
                    : common("noticePictureReview", { name: row.name })}
              </button>
            </li>
          ))}
        </ul>
      </SidePanel>
      {audience === "admin" ? (
        <PictureReviewPanel
          open={memberId != null}
          memberId={memberId}
          namespace={namespace}
          onClose={() => setMemberId(null)}
          onDecided={() => {
            setMemberId(null);
            load();
          }}
        />
      ) : null}
    </>
  );
}
