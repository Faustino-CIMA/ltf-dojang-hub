"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { Copy, KeyRound } from "lucide-react";

import { EntityTable } from "@/components/club-admin/entity-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ActionNotices, AppTextarea, FormPanel } from "@/components/ui/list-page-chrome";
import { Label } from "@/components/ui/label";
import { SidePanel } from "@/components/ui/side-panel";
import { LoadingCardGrid } from "@/components/ui/loading-card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Switch } from "@/components/ui/switch";
import { formatDisplayDate, formatDisplayDateTime } from "@/lib/date-display";
import {
  getOpsModules,
  mintProductCode,
  redeemProductCode,
  setClubModuleAssignment,
  type CatalogModule,
  type OpsModules,
} from "@/lib/modules-api";

function toneForStatus(status: string): "success" | "warning" | "danger" | "neutral" {
  if (status === "active") return "success";
  if (status === "expired") return "warning";
  if (status === "revoked" || status === "invalid") return "danger";
  return "neutral";
}

export function OpsModulesDesk() {
  const t = useTranslations("Ops");
  const [data, setData] = useState<OpsModules | null>(null);
  const [code, setCode] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [switchingOff, setSwitchingOff] = useState<{ clubId: number; moduleId: string; clubName: string } | null>(null);
  const [reason, setReason] = useState("");

  const load = useCallback(async () => {
    setErrorMessage(null);
    try {
      setData(await getOpsModules());
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("loadError"));
    }
  }, [t]);

  useEffect(() => {
    void load();
  }, [load]);

  const perClubEntitled = useMemo(
    () => (data?.modules ?? []).filter((row) => row.scope === "club" && row.entitled),
    [data],
  );

  const copyInstallId = async () => {
    if (!data?.install_id) return;
    try {
      await navigator.clipboard.writeText(data.install_id);
      setSuccessMessage(t("modulesInstallIdCopied"));
    } catch {
      setErrorMessage(t("saveError"));
    }
  };

  const redeem = async () => {
    setBusy(true);
    setErrorMessage(null);
    try {
      await redeemProductCode(code.trim());
      setCode("");
      setSuccessMessage(t("modulesRedeemed"));
      await load();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setBusy(false);
    }
  };

  const mintPreview = async () => {
    setBusy(true);
    setErrorMessage(null);
    try {
      const minted = await mintProductCode(["preview"]);
      setCode(minted.code);
      setSuccessMessage(t("modulesMinted"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setBusy(false);
    }
  };

  const mintClubMgmt = async () => {
    setBusy(true);
    setErrorMessage(null);
    try {
      const minted = await mintProductCode(["club_management"]);
      setCode(minted.code);
      setSuccessMessage(t("modulesMintedClubMgmt"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setBusy(false);
    }
  };

  const mintCalendar = async () => {
    setBusy(true);
    setErrorMessage(null);
    try {
      const minted = await mintProductCode(["event_calendar"]);
      setCode(minted.code);
      setSuccessMessage(t("modulesMintedCalendar"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setBusy(false);
    }
  };

  const mintCompetition = async () => {
    setBusy(true);
    setErrorMessage(null);
    try {
      const minted = await mintProductCode(["competition"]);
      setCode(minted.code);
      setSuccessMessage(t("modulesMintedCompetition"));
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setBusy(false);
    }
  };

  const toggleAssignment = async (clubId: number, moduleId: string, enabled: boolean, clubName: string) => {
    if (!enabled) {
      setReason("");
      setSwitchingOff({ clubId, moduleId, clubName });
      return;
    }
    setErrorMessage(null);
    try {
      await setClubModuleAssignment(clubId, moduleId, true);
      await load();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    }
  };

  const confirmSwitchOff = async () => {
    if (!switchingOff || !reason.trim()) return;
    setBusy(true);
    setErrorMessage(null);
    try {
      await setClubModuleAssignment(switchingOff.clubId, switchingOff.moduleId, false, reason.trim());
      setSwitchingOff(null);
      setReason("");
      await load();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setBusy(false);
    }
  };

  const moduleName = (moduleId: string, fallback: string) => {
    if (moduleId === "club_management") return t("modulesNameClubManagement");
    if (moduleId === "competition") return t("modulesNameCompetition");
    if (moduleId === "event_calendar") return t("modulesNameCalendar");
    if (moduleId === "preview") return t("modulesNamePreview");
    return fallback;
  };

  const redemptionStatus = (status: string) => {
    if (status === "active") return t("modulesRedemptionActive");
    if (status === "superseded") return t("modulesRedemptionSuperseded");
    if (status === "revoked") return t("modulesRedemptionRevoked");
    if (status === "expired") return t("modulesRedemptionExpired");
    if (status === "invalid") return t("modulesRedemptionInvalid");
    return status;
  };

  const assignmentEnabled = (clubId: number, moduleId: string) =>
    Boolean(data?.assignments.some((row) => row.club_id === clubId && row.module_id === moduleId && row.enabled));

  const statusLabel = (row: CatalogModule) => {
    if (row.status === "active") return t("modulesStatusActive");
    if (row.status === "expired") return t("modulesStatusExpired");
    return t("modulesStatusOff");
  };

  return (
    <>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      {data === null && !errorMessage ? (
        <LoadingCardGrid title={t("modulesTitle")} description={t("modulesSubtitle")} />
      ) : (
      <>
      <FormPanel>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm font-semibold text-foreground">{t("modulesInstallId")}</p>
            <p className="mt-1 font-mono text-sm text-muted">{data?.install_id || "—"}</p>
            <p className="mt-2 max-w-2xl text-sm text-muted">
              {data?.key_source === "env"
                ? data.can_mint_locally
                  ? t("modulesInstallHintEnv")
                  : t("modulesInstallHint")
                : t("modulesInstallHintLocal")}
            </p>
          </div>
          <Button type="button" variant="outline" onClick={() => void copyInstallId()} disabled={!data?.install_id}>
            <Copy className="size-4" aria-hidden />
            {t("modulesCopyInstallId")}
          </Button>
        </div>
      </FormPanel>

      <FormPanel>
        <div className="mb-3 flex items-center gap-2">
          <KeyRound className="size-4 text-muted" aria-hidden />
          <h2 className="text-lg font-semibold text-foreground">{t("modulesRedeemTitle")}</h2>
        </div>
        <p className="mb-4 text-sm text-muted">{t("modulesRedeemHint")}</p>
        <div className="flex flex-col gap-3 md:flex-row">
          <Input
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder={t("modulesCodePlaceholder")}
            className="font-mono"
            aria-label={t("modulesCodePlaceholder")}
          />
          <Button
            type="button"
            variant={code.trim() ? "primary" : "outline"}
            onClick={() => void redeem()}
            disabled={busy || !code.trim()}
          >
            {t("modulesRedeemAction")}
          </Button>
          {data?.can_mint_locally ? (
            <>
              <Button type="button" variant="outline" onClick={() => void mintPreview()} disabled={busy}>
                {t("modulesMintPreview")}
              </Button>
              <Button type="button" variant="outline" onClick={() => void mintCalendar()} disabled={busy}>
                {t("modulesMintCalendar")}
              </Button>
              <Button type="button" variant="outline" onClick={() => void mintCompetition()} disabled={busy}>
                {t("modulesMintCompetition")}
              </Button>
              <Button type="button" variant="outline" onClick={() => void mintClubMgmt()} disabled={busy}>
                {t("modulesMintClubMgmt")}
              </Button>
            </>
          ) : null}
        </div>
      </FormPanel>

      <FormPanel>
        <h2 className="text-lg font-semibold text-foreground">{t("modulesCatalogTitle")}</h2>
        <p className="mt-1 text-sm text-muted">{t("modulesCatalogHint")}</p>
        <div className="mt-3">
          <EntityTable
            columns={[
              {
                key: "label",
                header: t("modulesColModule"),
                render: (row) => moduleName(row.id, row.label),
              },
              {
                key: "scope",
                header: t("modulesColScope"),
                render: (row) => (row.scope === "club" ? t("modulesScopeClub") : t("modulesScopeInstall")),
              },
              {
                key: "status",
                header: t("colStatus"),
                render: (row) => (
                  <StatusBadge label={statusLabel(row)} tone={toneForStatus(row.status || "not_entitled")} />
                ),
              },
              {
                key: "shipped",
                header: t("modulesColShipped"),
                render: (row) => (row.shipped ? t("yes") : t("modulesNotShipped")),
              },
              {
                key: "expires_at",
                header: t("modulesColExpiry"),
                render: (row) => (row.expires_at ? formatDisplayDateTime(row.expires_at) : "—"),
              },
            ]}
            rows={data?.modules ?? []}
          />
        </div>
      </FormPanel>

      <FormPanel>
        <h2 className="text-lg font-semibold text-foreground">{t("modulesMatrixTitle")}</h2>
        <p className="mt-1 text-sm text-muted">{t("modulesMatrixHint")}</p>
        {perClubEntitled.length === 0 ? (
          <p className="mt-3 text-sm text-muted">{t("modulesMatrixEmpty")}</p>
        ) : (
          <div className="mt-3">
            <EntityTable
              rows={(data?.clubs ?? []).map((club) => ({ ...club, id: club.id }))}
              columns={[
                { key: "name", header: t("modulesColClub") },
                ...perClubEntitled.map((mod) => ({
                  key: mod.id,
                  header: moduleName(mod.id, mod.label),
                  render: (club: { id: number; name: string }) => {
                    const checked = assignmentEnabled(club.id, mod.id);
                    const assignment = data?.assignments.find(
                      (row) => row.club_id === club.id && row.module_id === mod.id,
                    );
                    return (
                      <div className="space-y-1">
                        <Switch
                          id={`mod-${club.id}-${mod.id}`}
                          checked={checked}
                          onCheckedChange={(next) => void toggleAssignment(club.id, mod.id, next, club.name)}
                          label={checked ? t("modulesOn") : t("modulesOff")}
                        />
                        {!checked && assignment?.switched_off_reason ? (
                          <p className="text-xs text-muted">
                            {t("modulesSwitchedOffReason", {
                              reason: assignment.switched_off_reason,
                              date: assignment.switched_off_at ? formatDisplayDate(assignment.switched_off_at) : "",
                            })}
                          </p>
                        ) : null}
                      </div>
                    );
                  },
                })),
              ]}
            />
          </div>
        )}
      </FormPanel>

      <FormPanel>
        <h2 className="text-lg font-semibold text-foreground">{t("modulesRedemptionsTitle")}</h2>
        <div className="mt-3">
          <EntityTable
            columns={[
              { key: "fingerprint_suffix", header: t("modulesColFingerprint") },
              {
                key: "modules",
                header: t("modulesColModule"),
                render: (row) => row.modules.map((moduleId) => moduleName(moduleId, moduleId)).join(", "),
              },
              {
                key: "status",
                header: t("colStatus"),
                render: (row) => <StatusBadge label={redemptionStatus(row.status)} tone={toneForStatus(row.status)} />,
              },
              {
                key: "redeemed_at",
                header: t("colCreated"),
                render: (row) => (row.redeemed_at ? formatDisplayDateTime(row.redeemed_at) : "—"),
              },
              {
                key: "expires_at",
                header: t("modulesColExpiry"),
                render: (row) => (row.expires_at ? formatDisplayDateTime(row.expires_at) : "—"),
              },
            ]}
            rows={(data?.redemptions ?? []).map((row) => ({ ...row, id: row.jti }))}
          />
        </div>
      </FormPanel>
      <SidePanel
        open={switchingOff !== null}
        title={t("modulesSwitchOffTitle")}
        closeLabel={t("modulesSwitchOffClose")}
        onClose={() => setSwitchingOff(null)}
        footer={
          <Button
            type="button"
            variant={reason.trim() ? "primary" : "outline"}
            disabled={busy || !reason.trim()}
            onClick={() => void confirmSwitchOff()}
          >
            {t("modulesSwitchOffConfirm")}
          </Button>
        }
      >
        <div className="space-y-2">
          <Label htmlFor="module-switch-off-reason" required>
            {t("modulesSwitchOffReason")}
          </Label>
          <AppTextarea
            id="module-switch-off-reason"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </div>
      </SidePanel>
      </>
      )}
    </>
  );
}
