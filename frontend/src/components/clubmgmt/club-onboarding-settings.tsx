"use client";

import { useEffect, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { FormPanel } from "@/components/ui/list-page-chrome";
import { Switch } from "@/components/ui/switch";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  createJoinInvite,
  getClubOnboarding,
  getJoinQr,
  rotateJoinLink,
  saveClubOnboarding,
  type ClubOnboardingSettings,
} from "@/lib/clubmgmt-api";

const emptySettings: ClubOnboardingSettings = {
  public_link_enabled: false,
  invites_enabled: false,
  equipment_note: "",
  photo_requirement: "optional",
  medico_requirement: "optional",
  show_membership_fees: true,
  show_license_fee: true,
  club_rules_enabled: false,
  fee_preview: { fees: [], license_fee: null },
  rules: [],
  join_url: "",
};

export function ClubOnboardingSettings({
  clubId,
  onError,
  onSuccess,
}: {
  clubId: number;
  onError: (message: string) => void;
  onSuccess: (message: string) => void;
}) {
  const t = useTranslations("ClubAdmin");
  const locale = useLocale();
  const [settings, setSettings] = useState<ClubOnboardingSettings>(emptySettings);
  const [saving, setSaving] = useState(false);
  const [ready, setReady] = useState(false);
  const [invitesLive, setInvitesLive] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [copiedInvite, setCopiedInvite] = useState("");

  useEffect(() => {
    let cancelled = false;
    getClubOnboarding(clubId, locale)
      .then((row) => {
        if (!cancelled) {
          setSettings({
            ...emptySettings,
            ...row,
            show_membership_fees: row.show_membership_fees !== false,
            show_license_fee: row.show_license_fee !== false,
            fee_preview: row.fee_preview ?? emptySettings.fee_preview,
          });
          setInvitesLive(row.invites_enabled);
          setReady(true);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) onError(error instanceof Error ? error.message : t("onboardingLoadError"));
      });
    return () => {
      cancelled = true;
    };
  }, [clubId, locale, onError, t]);

  async function saveSettings() {
    setSaving(true);
    try {
      const saved = await saveClubOnboarding(clubId, {
        public_link_enabled: settings.public_link_enabled,
        invites_enabled: settings.invites_enabled,
        equipment_note: settings.equipment_note,
        medico_requirement: settings.medico_requirement,
        show_membership_fees: settings.show_membership_fees,
        show_license_fee: settings.show_license_fee,
        club_rules_enabled: settings.club_rules_enabled,
      }, locale);
      setSettings(saved);
      setInvitesLive(saved.invites_enabled);
      onSuccess(t("onboardingSettingsSaved"));
    } catch (error) {
      onError(error instanceof Error ? error.message : t("onboardingLoadError"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-6 rounded-[var(--radius-card)] border border-border bg-card p-3">
      <div>
        <h2 className="text-lg font-semibold text-foreground">{t("onboardingTitle")}</h2>
        <p className="mt-2 text-sm text-muted">{t("onboardingHint")}</p>
      </div>

      <div className="space-y-3">
        <label className="flex items-start gap-2 text-sm text-foreground">
          <Checkbox
            checked={settings.public_link_enabled}
            onCheckedChange={(checked) => setSettings((current) => ({ ...current, public_link_enabled: checked === true }))}
            aria-label={t("onboardingPublicLink")}
          />
          <span>
            <span className="font-medium">{t("onboardingPublicLink")}</span>
            <span className="mt-1 block text-muted">{t("onboardingPublicLinkHint")}</span>
          </span>
        </label>
        {settings.join_url ? (
          <div className="space-y-2 pl-6">
            <Label htmlFor="onboarding-join-url">{t("onboardingLinkLabel")}</Label>
            <Input id="onboarding-join-url" readOnly value={settings.join_url} />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  void navigator.clipboard.writeText(settings.join_url).then(
                    () => onSuccess(t("onboardingCopied")),
                    () => onError(t("onboardingLoadError")),
                  );
                }}
              >
                {t("onboardingCopy")}
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  void rotateJoinLink(clubId, locale)
                    .then((saved) => {
                      setSettings(saved);
                      onSuccess(t("onboardingRotated"));
                    })
                    .catch((error: unknown) => onError(error instanceof Error ? error.message : t("onboardingLoadError")));
                }}
              >
                {t("onboardingRotate")}
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  void getJoinQr(clubId, locale)
                    .then((qr) => {
                      const link = document.createElement("a");
                      link.href = qr.png;
                      link.download = "join-qr.png";
                      link.click();
                    })
                    .catch((error: unknown) => onError(error instanceof Error ? error.message : t("onboardingLoadError")));
                }}
              >
                {t("onboardingDownloadQr")}
              </Button>
            </div>
            {settings.public_link_enabled ? null : <p className="text-xs text-muted">{t("onboardingLinkOff")}</p>}
          </div>
        ) : null}
        <label className="flex items-start gap-2 text-sm text-foreground">
          <Checkbox
            checked={settings.invites_enabled}
            onCheckedChange={(checked) => setSettings((current) => ({ ...current, invites_enabled: checked === true }))}
            aria-label={t("onboardingInvites")}
          />
          <span>
            <span className="font-medium">{t("onboardingInvites")}</span>
            <span className="mt-1 block text-muted">{t("onboardingInvitesHint")}</span>
          </span>
        </label>
        {invitesLive ? (
          <div className="space-y-2 pl-6">
            <Label htmlFor="onboarding-invite-email">{t("onboardingInviteEmail")}</Label>
            <Input id="onboarding-invite-email" type="email" value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={saving || !inviteEmail.trim()}
                onClick={() => {
                  setSaving(true);
                  void createJoinInvite(clubId, locale, inviteEmail.trim())
                    .then(() => {
                      setInviteEmail("");
                      onSuccess(t("onboardingInviteSent"));
                    })
                    .catch((error: unknown) => onError(error instanceof Error ? error.message : t("onboardingLoadError")))
                    .finally(() => setSaving(false));
                }}
              >
                {t("onboardingInviteSend")}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={saving}
                onClick={() => {
                  setSaving(true);
                  void createJoinInvite(clubId, locale)
                    .then((created) => {
                      setCopiedInvite(created.url || "");
                      if (created.url) {
                        void navigator.clipboard.writeText(created.url).catch(() => undefined);
                      }
                      onSuccess(t("onboardingInviteCopied"));
                    })
                    .catch((error: unknown) => onError(error instanceof Error ? error.message : t("onboardingLoadError")))
                    .finally(() => setSaving(false));
                }}
              >
                {t("onboardingInviteCopy")}
              </Button>
            </div>
            {copiedInvite ? <Input readOnly value={copiedInvite} aria-label={t("onboardingInviteOnce")} /> : null}
            <p className="text-xs text-muted">{t("onboardingInviteOnce")}</p>
          </div>
        ) : null}
      </div>

      <div className="space-y-2">
        <Label htmlFor="onboarding-equipment">{t("onboardingEquipment")}</Label>
        <p className="text-xs text-muted">{t("onboardingEquipmentHint")}</p>
        <textarea
          id="onboarding-equipment"
          className="min-h-24 w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 py-2 text-sm text-[var(--field-foreground)]"
          value={settings.equipment_note}
          maxLength={1000}
          onChange={(event) => setSettings((current) => ({ ...current, equipment_note: event.target.value }))}
        />
      </div>

      <FormPanel className="space-y-2">
        <Switch
          id="onboarding-club-rules"
          checked={settings.club_rules_enabled}
          onCheckedChange={(checked) => setSettings((current) => ({ ...current, club_rules_enabled: checked }))}
          label={t("onboardingClubRules")}
        />
        <p className="text-sm text-muted">{t("onboardingClubRulesHint")}</p>
      </FormPanel>

      <div className="space-y-3">
        <label className="flex items-start gap-2 text-sm text-foreground">
          <Checkbox
            checked={settings.show_membership_fees}
            onCheckedChange={(checked) => setSettings((current) => ({ ...current, show_membership_fees: checked === true }))}
            aria-label={t("onboardingShowMembershipFees")}
          />
          <span className="font-medium">{t("onboardingShowMembershipFees")}</span>
        </label>
        <label className="flex items-start gap-2 text-sm text-foreground">
          <Checkbox
            checked={settings.show_license_fee}
            onCheckedChange={(checked) => setSettings((current) => ({ ...current, show_license_fee: checked === true }))}
            aria-label={t("onboardingShowLicenseFee")}
          />
          <span className="font-medium">{t("onboardingShowLicenseFee")}</span>
        </label>
        <div className="space-y-2 rounded-[var(--radius-card)] border border-border bg-secondary p-3">
          <h3 className="text-sm font-semibold text-foreground">{t("onboardingFeePreview")}</h3>
          <ul className="space-y-1 text-sm text-foreground">
            {(settings.fee_preview?.fees ?? []).map((fee) => (
              <li key={fee.name}>
                {fee.name} · {fee.amount} EUR · {(fee.invoices ?? []).join(", ")} EUR
              </li>
            ))}
            {settings.fee_preview?.license_fee ? (
              <li>
                {settings.fee_preview.license_fee.name} · {settings.fee_preview.license_fee.amount} EUR
              </li>
            ) : null}
          </ul>
          <p className="text-sm text-muted">{t("onboardingFeeNote")}</p>
        </div>
      </div>

      <Button type="button" onClick={() => void saveSettings()} disabled={saving || !ready}>
        {t("onboardingSave")}
      </Button>
    </section>
  );
}
