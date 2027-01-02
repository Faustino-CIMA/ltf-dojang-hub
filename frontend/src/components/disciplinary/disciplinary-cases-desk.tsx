"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { EntityTable } from "@/components/club-admin/entity-table";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { FilePicker } from "@/components/ui/file-picker";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ActionNotices, AppTextarea, FormPanel } from "@/components/ui/list-page-chrome";
import { PopoverSelect } from "@/components/ui/popover-select";
import { SidePanel } from "@/components/ui/side-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import {
  closeDisciplinaryCase,
  createDisciplinaryDraft,
  downloadDisciplinaryDocument,
  getDisciplinaryCase,
  getDisciplinarySettings,
  liftDisciplinarySanction,
  listDisciplinaryCases,
  notifyDisciplinaryCase,
  recordDisciplinaryAppeal,
  recordDisciplinaryAppealDecision,
  recordDisciplinaryDecision,
  recordDisciplinaryDefense,
  listDisciplinaryClubs,
  searchDisciplinaryMembers,
  uploadDisciplinaryEvidence,
  withdrawDisciplinaryCase,
  type DisciplinaryCaseDetail,
  type DisciplinaryCaseListItem,
  type DisciplinaryClubOption,
  type DisciplinaryMemberOption,
} from "@/lib/disciplinary-api";

type Mode = "operator" | "committee";

export function DisciplinaryCasesDesk({ mode }: { mode: Mode }) {
  const t = useTranslations("Disciplinary");
  const common = useTranslations("Common");
  const [rows, setRows] = useState<DisciplinaryCaseListItem[]>([]);
  const [detail, setDetail] = useState<DisciplinaryCaseDetail | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const operator = mode === "operator";

  const load = useCallback(() => {
    setLoading(true);
    listDisciplinaryCases()
      .then(setRows)
      .catch((caught: unknown) => setError(caught instanceof Error ? caught.message : t("loadError")))
      .finally(() => setLoading(false));
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  async function openCase(row: DisciplinaryCaseListItem) {
    setError(null);
    try {
      setDetail(await getDisciplinaryCase(row.id));
    } catch (caught: unknown) {
      setError(caught instanceof Error ? caught.message : t("loadError"));
    }
  }

  return (
    <div className="space-y-3">
      <ActionNotices error={error} success={saved} onDismiss={() => { setError(null); setSaved(null); }} />
      {operator ? (
        <div className="flex justify-end">
          <Button type="button" onClick={() => setCreating(true)}>
            {t("openDraft")}
          </Button>
        </div>
      ) : null}
      {loading ? <p className="text-sm text-muted">{common("loading")}</p> : null}
      {!loading && rows.length === 0 ? (
        <EmptyState title={t("emptyTitle")} description={t("emptySubtitle")} />
      ) : null}
      {!loading && rows.length > 0 ? (
        <EntityTable
          rows={rows}
          onRowClick={(row) => void openCase(row)}
          columns={[
            { key: "subject", header: t("subject"), render: (row) => row.subject_name },
            { key: "club", header: t("club"), render: (row) => row.subject_club_name },
            {
              key: "status",
              header: t("status"),
              render: (row) => <StatusBadge label={t(`status_${row.status}`)} tone="warning" />,
            },
            {
              key: "due",
              header: t("defenseDue"),
              render: (row) => (row.defense_due_on ? formatDisplayDate(row.defense_due_on) : ""),
            },
          ]}
        />
      ) : null}
      {creating ? (
        <DraftPanel
          onClose={() => setCreating(false)}
          onCreated={(created) => {
            setCreating(false);
            setDetail(created);
            setSaved(t("draftSaved"));
            load();
          }}
          onError={setError}
        />
      ) : null}
      {detail ? (
        <CasePanel
          detail={detail}
          operator={operator}
          closeLabel={common("modalClose")}
          onClose={() => setDetail(null)}
          onChanged={(next, message) => {
            setDetail(next);
            setSaved(message);
            load();
          }}
          onError={setError}
        />
      ) : null}
    </div>
  );
}

function DraftPanel({
  onClose,
  onCreated,
  onError,
}: {
  onClose: () => void;
  onCreated: (created: DisciplinaryCaseDetail) => void;
  onError: (message: string) => void;
}) {
  const t = useTranslations("Disciplinary");
  const common = useTranslations("Common");
  const [query, setQuery] = useState("");
  const [members, setMembers] = useState<DisciplinaryMemberOption[]>([]);
  const [clubs, setClubs] = useState<DisciplinaryClubOption[]>([]);
  const [clubId, setClubId] = useState("");
  const [memberId, setMemberId] = useState<number | null>(null);
  const [ssnMissing, setSsnMissing] = useState(false);
  const [summary, setSummary] = useState("");
  const [proposed, setProposed] = useState("none");
  const [immediate, setImmediate] = useState(false);
  const [autoSuspend, setAutoSuspend] = useState(false);
  const [defenseDays, setDefenseDays] = useState(14);
  const [banDays, setBanDays] = useState(90);
  const [banMode, setBanMode] = useState("fixed");
  const [appealDays, setAppealDays] = useState(14);

  useEffect(() => {
    getDisciplinarySettings()
      .then((settings) => {
        setDefenseDays(settings.defense_days);
        setBanDays(settings.revocation_ban_days);
        setAppealDays(settings.appeal_days);
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    listDisciplinaryClubs()
      .then(setClubs)
      .catch(() => setClubs([]));
  }, []);

  useEffect(() => {
    searchDisciplinaryMembers(query, clubId)
      .then(setMembers)
      .catch(() => setMembers([]));
  }, [query, clubId]);

  async function save() {
    if (!memberId || !summary.trim()) {
      onError(t("draftNeedFields"));
      return;
    }
    try {
      const created = await createDisciplinaryDraft({
        subject_member: memberId,
        summary: summary.trim(),
        proposed_sanction: proposed,
        suspend_immediately: immediate,
        auto_suspend_after_defense: autoSuspend,
        defense_days: defenseDays,
        revocation_ban_days: banDays,
        revocation_ban_mode: banMode,
        appeal_days: appealDays,
      });
      onCreated(created);
    } catch (caught: unknown) {
      onError(caught instanceof Error ? caught.message : t("saveError"));
    }
  }

  return (
    <SidePanel open title={t("openDraft")} closeLabel={common("modalClose")} onClose={onClose} wide>
      <div className="space-y-3">
        <div className="space-y-2">
          <Label htmlFor="disciplinary-club-filter">{t("club")}</Label>
          <PopoverSelect
            ariaLabel={t("club")}
            value={clubId}
            onValueChange={(value) => {
              setClubId(value);
              setMemberId(null);
              setSsnMissing(false);
            }}
            options={[
              { value: "", label: t("allClubs") },
              ...clubs.map((club) => ({ value: String(club.id), label: club.name })),
            ]}
            searchable
            searchPlaceholder={t("club")}
            className="w-full"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="disciplinary-member-search" required>
            {t("subject")}
          </Label>
          <Input
            id="disciplinary-member-search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <ul className="space-y-1">
            {members.map((member) => (
              <li key={member.id}>
                <button
                  type="button"
                  className="w-full rounded-[var(--radius-form)] border border-border px-3 py-2 text-left text-sm"
                  onClick={() => {
                    setMemberId(member.id);
                    setQuery(member.name);
                    setSsnMissing(Boolean(member.ssn_missing));
                  }}
                >
                  {member.name}
                  {member.club_name ? ` · ${member.club_name}` : ""}
                </button>
              </li>
            ))}
          </ul>
          {ssnMissing ? <p className="text-sm text-foreground">{t("ssnMissing")}</p> : null}
        </div>
        <div className="space-y-2">
          <Label htmlFor="disciplinary-facts" required>
            {t("facts")}
          </Label>
          <AppTextarea id="disciplinary-facts" value={summary} onChange={(event) => setSummary(event.target.value)} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="disciplinary-proposed">{t("proposedSanction")}</Label>
          <select
            id="disciplinary-proposed"
            className="h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 text-sm"
            value={proposed}
            onChange={(event) => setProposed(event.target.value)}
          >
            <option value="none">{t("sanction_none")}</option>
            <option value="suspension">{t("sanction_suspension")}</option>
            <option value="revocation">{t("sanction_revocation")}</option>
          </select>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <Checkbox checked={immediate} onCheckedChange={(value) => setImmediate(value === true)} />
          {t("suspendImmediately")}
        </label>
        <label className="flex items-center gap-2 text-sm">
          <Checkbox checked={autoSuspend} onCheckedChange={(value) => setAutoSuspend(value === true)} />
          {t("autoSuspendAfterDefense")}
        </label>
        <div className="space-y-2">
          <Label htmlFor="disciplinary-case-defense-days">{t("defenseDays")}</Label>
          <Input
            id="disciplinary-case-defense-days"
            type="number"
            value={defenseDays}
            onChange={(event) => setDefenseDays(Number(event.target.value))}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="disciplinary-case-ban-mode">{t("banMode")}</Label>
          <select
            id="disciplinary-case-ban-mode"
            className="h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 text-sm"
            value={banMode}
            onChange={(event) => setBanMode(event.target.value)}
          >
            <option value="fixed">{t("banModeFixed")}</option>
            <option value="open_ended">{t("banModeOpen")}</option>
          </select>
        </div>
        {banMode === "fixed" ? (
          <div className="space-y-2">
            <Label htmlFor="disciplinary-case-ban-days">{t("banDays")}</Label>
            <Input
              id="disciplinary-case-ban-days"
              type="number"
              value={banDays}
              onChange={(event) => setBanDays(Number(event.target.value))}
            />
          </div>
        ) : null}
        <div className="space-y-2">
          <Label htmlFor="disciplinary-case-appeal-days">{t("appealDays")}</Label>
          <Input
            id="disciplinary-case-appeal-days"
            type="number"
            value={appealDays}
            onChange={(event) => setAppealDays(Number(event.target.value))}
          />
        </div>
        <p className="text-sm text-muted">{t("licenseUnchanged")}</p>
        <Button type="button" onClick={() => void save()}>
          {t("saveDraft")}
        </Button>
      </div>
    </SidePanel>
  );
}

function CasePanel({
  detail,
  operator,
  closeLabel,
  onClose,
  onChanged,
  onError,
}: {
  detail: DisciplinaryCaseDetail;
  operator: boolean;
  closeLabel: string;
  onClose: () => void;
  onChanged: (next: DisciplinaryCaseDetail, message: string) => void;
  onError: (message: string) => void;
}) {
  const t = useTranslations("Disciplinary");
  const [defenseText, setDefenseText] = useState("");
  const [defenseFile, setDefenseFile] = useState<File | null>(null);
  const [decision, setDecision] = useState("no_sanction");
  const [reason, setReason] = useState("");
  const [starts, setStarts] = useState("");
  const [ends, setEnds] = useState("");
  const [banUntil, setBanUntil] = useState(detail.revocation_ban_until ?? "");
  const [banMode, setBanMode] = useState(detail.revocation_ban_mode || "fixed");
  const [appealText, setAppealText] = useState("");
  const [appealFile, setAppealFile] = useState<File | null>(null);
  const [evidenceFile, setEvidenceFile] = useState<File | null>(null);
  const [appealDecision, setAppealDecision] = useState("upheld");
  const [liftOpen, setLiftOpen] = useState(false);
  const [liftReason, setLiftReason] = useState("");
  const decided = detail.status === "decided" || detail.status === "appeal_open" || detail.status === "appeal_decided";
  const closedOpenBan =
    detail.status === "closed" &&
    detail.revocation_ban_mode === "open_ended" &&
    detail.decision === "revocation";
  const canLift =
    operator &&
    !detail.lifted_at &&
    detail.status !== "draft" &&
    detail.status !== "withdrawn" &&
    (closedOpenBan || (detail.status !== "closed" && (detail.suspend_immediately || decided)));

  async function run(action: () => Promise<DisciplinaryCaseDetail>, message: string) {
    try {
      onChanged(await action(), message);
    } catch (caught: unknown) {
      onError(caught instanceof Error ? caught.message : t("saveError"));
    }
  }

  return (
    <SidePanel open title={detail.subject_name} closeLabel={closeLabel} onClose={onClose} wide>
      <div className="space-y-3">
        <StatusBadge label={t(`status_${detail.status}`)} tone="warning" />
        <p className="text-sm text-foreground">{detail.summary}</p>
        {detail.guardian_email_missing ? <p className="text-sm text-foreground">{t("guardianEmailMissing")}</p> : null}
        {detail.subject_ssn_missing ? <p className="text-sm text-foreground">{t("ssnMissing")}</p> : null}
        {detail.defense_due_on ? (
          <p className="text-sm text-muted">
            {t("defenseDue")}: {formatDisplayDate(detail.defense_due_on)}
          </p>
        ) : null}
        {detail.appeal_due_on ? (
          <p className="text-sm text-muted">
            {t("appealDue")}: {formatDisplayDate(detail.appeal_due_on)}
          </p>
        ) : null}
        {detail.suspension_starts_on || detail.suspension_ends_on ? (
          <p className="text-sm text-muted">
            {t("suspensionStart")}: {formatDisplayDate(detail.suspension_starts_on)}
            {" · "}
            {t("suspensionEnd")}: {formatDisplayDate(detail.suspension_ends_on)}
          </p>
        ) : null}
        {detail.revocation_ban_mode === "open_ended" && detail.decision === "revocation" ? (
          <p className="text-sm text-muted">
            {t("banUntil")}: {t("banUntilLifted")}
          </p>
        ) : detail.revocation_ban_until ? (
          <p className="text-sm text-muted">
            {t("banUntil")}: {formatDisplayDate(detail.revocation_ban_until)}
          </p>
        ) : null}
        {detail.regulation_version ? <p className="text-sm text-muted">{t("regulationLinked")}</p> : null}
        {detail.documents.map((document) => (
          <Button
            key={document.id}
            type="button"
            variant="outline"
            onClick={() =>
              void downloadDisciplinaryDocument(
                `/api/disciplinary/cases/${detail.id}/documents/${document.id}/file/`,
                document.filename,
              )
            }
          >
            {document.filename}
          </Button>
        ))}
        {detail.defense ? <p className="text-sm text-foreground">{detail.defense.text}</p> : null}
        {operator ? (
          <FormPanel>
            <div className="space-y-2">
              <Label htmlFor="disciplinary-evidence-file">{t("addEvidence")}</Label>
              <FilePicker
                id="disciplinary-evidence-file"
                accept=".pdf,.png,.jpg,.jpeg"
                file={evidenceFile}
                chooseLabel={t("chooseFile")}
                replaceLabel={t("replaceFile")}
                removeLabel={t("removeFile")}
                emptyLabel={t("noFile")}
                onChange={setEvidenceFile}
              />
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  if (!evidenceFile) {
                    onError(t("evidenceNeedFile"));
                    return;
                  }
                  void run(() => uploadDisciplinaryEvidence(detail.id, evidenceFile), t("evidenceSaved"));
                }}
              >
                {t("addEvidence")}
              </Button>
            </div>
          </FormPanel>
        ) : null}
        {operator && detail.status === "draft" ? (
          <Button type="button" onClick={() => void run(() => notifyDisciplinaryCase(detail.id), t("noticeSent"))}>
            {t("sendNotice")}
          </Button>
        ) : null}
        {operator && (detail.status === "notified" || detail.status === "defense_open" || detail.status === "defense_closed") ? (
          <FormPanel>
            <div className="space-y-2">
              <Label htmlFor="disciplinary-record-defense">{t("recordDefense")}</Label>
              <AppTextarea
                id="disciplinary-record-defense"
                value={defenseText}
                onChange={(event) => setDefenseText(event.target.value)}
              />
              <FilePicker
                id="disciplinary-record-defense-file"
                accept=".pdf,.png,.jpg,.jpeg"
                file={defenseFile}
                chooseLabel={t("chooseFile")}
                replaceLabel={t("replaceFile")}
                removeLabel={t("removeFile")}
                emptyLabel={t("noFile")}
                onChange={setDefenseFile}
              />
              <Button
                type="button"
                variant="outline"
                onClick={() =>
                  void run(
                    () => recordDisciplinaryDefense(detail.id, defenseText, defenseFile ? [defenseFile] : []),
                    t("defenseSaved"),
                  )
                }
              >
                {t("recordDefense")}
              </Button>
            </div>
          </FormPanel>
        ) : null}
        {operator && detail.status === "defense_closed" ? (
          <FormPanel>
            <div className="space-y-2">
              <Label htmlFor="disciplinary-decision">{t("recordDecision")}</Label>
              <select
                id="disciplinary-decision"
                className="h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 text-sm"
                value={decision}
                onChange={(event) => setDecision(event.target.value)}
              >
                <option value="no_sanction">{t("decision_no_sanction")}</option>
                <option value="suspension">{t("decision_suspension")}</option>
                <option value="revocation">{t("decision_revocation")}</option>
              </select>
              <AppTextarea value={reason} onChange={(event) => setReason(event.target.value)} />
              {decision === "suspension" ? (
                <>
                  <Label htmlFor="disciplinary-suspension-start">{t("suspensionStart")}</Label>
                  <Input id="disciplinary-suspension-start" type="date" value={starts} onChange={(event) => setStarts(event.target.value)} />
                  <Label htmlFor="disciplinary-suspension-end">{t("suspensionEnd")}</Label>
                  <Input id="disciplinary-suspension-end" type="date" value={ends} onChange={(event) => setEnds(event.target.value)} />
                </>
              ) : null}
              {decision === "revocation" ? (
                <>
                  <Label htmlFor="disciplinary-decision-ban-mode">{t("banMode")}</Label>
                  <select
                    id="disciplinary-decision-ban-mode"
                    className="h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 text-sm"
                    value={banMode}
                    onChange={(event) => setBanMode(event.target.value)}
                  >
                    <option value="fixed">{t("banModeFixed")}</option>
                    <option value="open_ended">{t("banModeOpen")}</option>
                  </select>
                  {banMode === "fixed" ? (
                    <>
                      <Label htmlFor="disciplinary-ban-until">{t("banUntil")}</Label>
                      <Input id="disciplinary-ban-until" type="date" value={banUntil} onChange={(event) => setBanUntil(event.target.value)} />
                    </>
                  ) : (
                    <p className="text-sm text-muted">{t("banUntilLifted")}</p>
                  )}
                </>
              ) : null}
              <Button
                type="button"
                onClick={() =>
                  void run(
                    () =>
                      recordDisciplinaryDecision(detail.id, {
                        decision,
                        decision_reason: reason,
                        suspension_starts_on: starts,
                        suspension_ends_on: ends,
                        revocation_ban_until: banMode === "fixed" ? banUntil : "",
                        revocation_ban_mode: banMode,
                      }),
                    t("decisionSaved"),
                  )
                }
              >
                {t("recordDecision")}
              </Button>
            </div>
          </FormPanel>
        ) : null}
        {decided ? (
          <FormPanel>
            <p className="text-sm text-foreground">{t("decisionSaved")}</p>
            <p className="text-sm text-muted">{t("nextStepAppeal")}</p>
            {detail.decision_reason ? <p className="text-sm text-foreground">{detail.decision_reason}</p> : null}
          </FormPanel>
        ) : null}
        {canLift ? (
          <FormPanel>
            {liftOpen ? (
              <div className="space-y-2">
                <Label htmlFor="disciplinary-lift-reason">{t("liftReason")}</Label>
                <AppTextarea
                  id="disciplinary-lift-reason"
                  value={liftReason}
                  onChange={(event) => setLiftReason(event.target.value)}
                />
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => void run(() => liftDisciplinarySanction(detail.id, liftReason), t("liftSaved"))}
                >
                  {t("confirmLift")}
                </Button>
              </div>
            ) : (
              <Button type="button" variant="outline" onClick={() => setLiftOpen(true)}>
                {detail.revocation_ban_mode === "open_ended" ? t("closeBan") : t("earlyLift")}
              </Button>
            )}
          </FormPanel>
        ) : null}
        {operator && detail.status === "decided" ? (
          <FormPanel>
            <Label htmlFor="disciplinary-record-appeal">{t("recordAppeal")}</Label>
            <AppTextarea
              id="disciplinary-record-appeal"
              value={appealText}
              onChange={(event) => setAppealText(event.target.value)}
            />
            <FilePicker
              id="disciplinary-record-appeal-file"
              accept=".pdf,.png,.jpg,.jpeg"
              file={appealFile}
              chooseLabel={t("chooseFile")}
              replaceLabel={t("replaceFile")}
              removeLabel={t("removeFile")}
              emptyLabel={t("noFile")}
              onChange={setAppealFile}
            />
            <Button
              type="button"
              variant="outline"
              onClick={() =>
                void run(
                  () => recordDisciplinaryAppeal(detail.id, appealText, appealFile ? [appealFile] : []),
                  t("appealSaved"),
                )
              }
            >
              {t("recordAppeal")}
            </Button>
          </FormPanel>
        ) : null}
        {detail.appeal ? <p className="text-sm text-foreground">{detail.appeal.text}</p> : null}
        {operator && detail.status === "appeal_open" ? (
          <FormPanel>
            <select
              className="h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 text-sm"
              value={appealDecision}
              onChange={(event) => setAppealDecision(event.target.value)}
            >
              <option value="upheld">{t("appeal_upheld")}</option>
              <option value="varied">{t("appeal_varied")}</option>
              <option value="overturned">{t("appeal_overturned")}</option>
            </select>
            <AppTextarea value={reason} onChange={(event) => setReason(event.target.value)} />
            <Button
              type="button"
              onClick={() =>
                void run(
                  () =>
                    recordDisciplinaryAppealDecision(detail.id, {
                      appeal_decision: appealDecision,
                      appeal_decision_reason: reason,
                    }),
                  t("appealDecisionSaved"),
                )
              }
            >
              {t("recordAppealDecision")}
            </Button>
          </FormPanel>
        ) : null}
        {operator && (detail.status === "decided" || detail.status === "appeal_decided") ? (
          <Button type="button" variant="outline" onClick={() => void run(() => closeDisciplinaryCase(detail.id), t("caseClosed"))}>
            {t("closeCase")}
          </Button>
        ) : null}
        {operator && ["draft", "notified", "defense_open", "defense_closed"].includes(detail.status) ? (
          <Button
            type="button"
            variant="outline"
            onClick={() => void run(() => withdrawDisciplinaryCase(detail.id), t("caseWithdrawn"))}
          >
            {t("withdrawCase")}
          </Button>
        ) : null}
      </div>
    </SidePanel>
  );
}
