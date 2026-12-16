"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";

import { EntityTable } from "@/components/club-admin/entity-table";
import { EmptyState } from "@/components/club-admin/empty-state";
import { Button } from "@/components/ui/button";
import { DeleteConfirmModal } from "@/components/ui/delete-confirm-modal";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ActionNotices, AppTextarea, FormPanel } from "@/components/ui/list-page-chrome";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { SidePanel } from "@/components/ui/side-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { Switch } from "@/components/ui/switch";
import { apiRequest } from "@/lib/api";
import { isValidIban } from "@/lib/iban";

export type PaymentReception = {
  id: number;
  kind: string;
  name: string;
  enabled: boolean;
  show_on_invoices: boolean;
  is_default: boolean;
  sort_order: number;
  instructions: string;
  account_holder: string;
  iban: string;
  bic: string;
  bank_name: string;
  alias: string;
  link: string;
};

const KINDS = ["bank_transfer", "wero", "payconiq", "paypal", "card", "cash", "other"] as const;

const EMPTY = {
  kind: "bank_transfer",
  name: "",
  enabled: true,
  show_on_invoices: true,
  is_default: false,
  instructions: "",
  account_holder: "",
  iban: "",
  bic: "",
  bank_name: "",
  alias: "",
  link: "",
};

type Draft = typeof EMPTY;

function endpoint(scope: { clubId?: number }) {
  return scope.clubId
    ? `/api/clubs/${scope.clubId}/payment-receptions/`
    : "/api/federation-profile/payment-receptions/";
}

export function PaymentReceptionsDesk({ clubId }: { clubId?: number }) {
  const t = useTranslations("Common");
  const [rows, setRows] = useState<PaymentReception[]>([]);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [removeId, setRemoveId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    const data = await apiRequest<PaymentReception[]>(endpoint({ clubId }));
    setRows(data);
  }, [clubId]);

  useEffect(() => {
    let cancelled = false;
    load()
      .catch((error: unknown) => {
        if (!cancelled) setErrorMessage(error instanceof Error ? error.message : t("paymentReceptionsLoadError"));
      });
    return () => {
      cancelled = true;
    };
  }, [load, t]);

  function openCreate() {
    setEditingId(null);
    setDraft({ ...EMPTY });
    setErrorMessage(null);
  }

  function openEdit(row: PaymentReception) {
    setEditingId(row.id);
    setDraft({
      kind: row.kind,
      name: row.name,
      enabled: row.enabled,
      show_on_invoices: row.show_on_invoices,
      is_default: row.is_default,
      instructions: row.instructions || "",
      account_holder: row.account_holder || "",
      iban: row.iban || "",
      bic: row.bic || "",
      bank_name: row.bank_name || "",
      alias: row.alias || "",
      link: row.link || "",
    });
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!draft) return;
    if (draft.kind === "bank_transfer" && !isValidIban(draft.iban)) {
      setErrorMessage(t("paymentReceptionIbanInvalid"));
      return;
    }
    setSaving(true);
    setErrorMessage(null);
    try {
      const path = editingId ? `${endpoint({ clubId })}${editingId}/` : endpoint({ clubId });
      await apiRequest(path, {
        method: editingId ? "PATCH" : "POST",
        body: JSON.stringify(draft),
      });
      setDraft(null);
      setSuccessMessage(t("paymentReceptionSaved"));
      await load();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("paymentReceptionsLoadError"));
    } finally {
      setSaving(false);
    }
  }

  async function reorder(next: PaymentReception[]) {
    setRows(next);
    try {
      const saved = await apiRequest<PaymentReception[]>(`${endpoint({ clubId })}reorder/`, {
        method: "POST",
        body: JSON.stringify({ ids: next.map((row) => row.id) }),
      });
      setRows(saved);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("paymentReceptionsLoadError"));
      await load();
    }
  }

  function move(row: PaymentReception, direction: -1 | 1) {
    const index = rows.findIndex((item) => item.id === row.id);
    const target = index + direction;
    if (index < 0 || target < 0 || target >= rows.length) return;
    const next = rows.slice();
    const [item] = next.splice(index, 1);
    next.splice(target, 0, item);
    void reorder(next);
  }

  const kindLabel = (kind: string) => {
    if (kind === "bank_transfer") return t("paymentTypeBank");
    if (kind === "wero") return t("paymentTypeWero");
    if (kind === "payconiq") return t("paymentTypePayconiq");
    if (kind === "paypal") return t("paymentTypePaypal");
    if (kind === "card") return t("paymentTypeCard");
    if (kind === "cash") return t("paymentTypeCash");
    return t("paymentTypeOther");
  };

  return (
    <div className="space-y-3">
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      <FormPanel>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-section text-foreground">{t("paymentReceptionsTitle")}</h2>
            <p className="mt-2 text-sm text-muted">{t("paymentReceptionsHint")}</p>
          </div>
          <Button type="button" onClick={openCreate}>
            {t("paymentReceptionAdd")}
          </Button>
        </div>
      </FormPanel>
      {rows.length === 0 ? (
        <EmptyState title={t("paymentReceptionEmpty")} description="" />
      ) : (
        <EntityTable
          columns={[
            { key: "name", header: t("paymentReceptionName") },
            { key: "kind", header: t("paymentReceptionType"), render: (row: PaymentReception) => kindLabel(row.kind) },
            {
              key: "enabled",
              header: t("paymentReceptionEnabled"),
              render: (row: PaymentReception) => (
                <StatusBadge label={row.enabled ? t("paymentReceptionOn") : t("paymentReceptionOff")} tone={row.enabled ? "success" : "neutral"} />
              ),
            },
            {
              key: "show_on_invoices",
              header: t("paymentReceptionShowOnInvoices"),
              render: (row: PaymentReception) => (
                <StatusBadge
                  label={row.show_on_invoices ? t("paymentReceptionOn") : t("paymentReceptionOff")}
                  tone={row.show_on_invoices ? "success" : "neutral"}
                />
              ),
            },
            {
              key: "actions",
              header: t("rowActionsLabel"),
              render: (row: PaymentReception) => (
                <RowActionMenu
                  label={t("rowActionsLabel")}
                  actions={[
                    { key: "edit", icon: <Pencil aria-hidden />, label: t("paymentReceptionEdit"), onSelect: () => openEdit(row) },
                    { key: "up", label: t("paymentReceptionMoveUp"), onSelect: () => move(row, -1) },
                    { key: "down", label: t("paymentReceptionMoveDown"), onSelect: () => move(row, 1) },
                    { key: "delete", icon: <Trash2 aria-hidden />, label: t("paymentReceptionDelete"), destructive: true, onSelect: () => setRemoveId(row.id) },
                  ]}
                />
              ),
            },
          ]}
          rows={rows}
        />
      )}
      <SidePanel
        open={draft !== null}
        wide
        title={editingId ? t("paymentReceptionEdit") : t("paymentReceptionAdd")}
        closeLabel={t("modalClose")}
        onClose={() => setDraft(null)}
        footer={
          <Button type="submit" form="payment-reception-form" disabled={saving}>
            {saving ? t("paymentReceptionSaving") : t("paymentReceptionSave")}
          </Button>
        }
      >
        {draft ? (
          <form id="payment-reception-form" className="grid gap-4 md:grid-cols-2" onSubmit={(event) => void save(event)}>
            <div className="space-y-2">
              <Label htmlFor="reception-type" required>{t("paymentReceptionType")}</Label>
              <Select value={draft.kind} onValueChange={(kind) => setDraft({ ...draft, kind })}>
                <SelectTrigger id="reception-type"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {KINDS.map((kind) => (
                    <SelectItem key={kind} value={kind}>{kindLabel(kind)}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="reception-name" required>{t("paymentReceptionName")}</Label>
              <Input id="reception-name" value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} required />
            </div>
            {draft.kind === "bank_transfer" ? (
              <>
                <div className="space-y-2">
                  <Label htmlFor="reception-holder">{t("paymentReceptionAccountHolder")}</Label>
                  <Input id="reception-holder" value={draft.account_holder} onChange={(event) => setDraft({ ...draft, account_holder: event.target.value })} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="reception-iban" required>{t("paymentReceptionIban")}</Label>
                  <Input id="reception-iban" value={draft.iban} onChange={(event) => setDraft({ ...draft, iban: event.target.value })} required />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="reception-bic">{t("paymentReceptionBic")}</Label>
                  <Input id="reception-bic" value={draft.bic} onChange={(event) => setDraft({ ...draft, bic: event.target.value })} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="reception-bank">{t("paymentReceptionBankName")}</Label>
                  <Input id="reception-bank" value={draft.bank_name} onChange={(event) => setDraft({ ...draft, bank_name: event.target.value })} />
                </div>
              </>
            ) : null}
            {draft.kind === "wero" || draft.kind === "paypal" ? (
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="reception-alias" required={draft.kind === "wero"}>{draft.kind === "wero" ? t("paymentReceptionWeroAlias") : t("paymentReceptionPaypalAlias")}</Label>
                <Input id="reception-alias" value={draft.alias} onChange={(event) => setDraft({ ...draft, alias: event.target.value })} required={draft.kind === "wero"} />
              </div>
            ) : null}
            {draft.kind === "payconiq" || draft.kind === "paypal" || draft.kind === "card" || draft.kind === "other" ? (
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="reception-link" required={draft.kind === "payconiq" || draft.kind === "card"}>{t("paymentReceptionLink")}</Label>
                <Input id="reception-link" value={draft.link} onChange={(event) => setDraft({ ...draft, link: event.target.value })} required={draft.kind === "payconiq" || draft.kind === "card"} />
              </div>
            ) : null}
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="reception-instructions">{t("paymentReceptionInstructions")}</Label>
              <AppTextarea id="reception-instructions" value={draft.instructions} onChange={(event) => setDraft({ ...draft, instructions: event.target.value })} />
            </div>
            <Switch id="reception-enabled" checked={draft.enabled} onCheckedChange={(enabled) => setDraft({ ...draft, enabled })} label={t("paymentReceptionEnabled")} />
            <Switch id="reception-show" checked={draft.show_on_invoices} onCheckedChange={(show_on_invoices) => setDraft({ ...draft, show_on_invoices })} label={t("paymentReceptionShowOnInvoices")} />
            <Switch id="reception-default" checked={draft.is_default} onCheckedChange={(is_default) => setDraft({ ...draft, is_default })} label={t("paymentReceptionDefault")} />
          </form>
        ) : null}
      </SidePanel>
      <DeleteConfirmModal
        isOpen={removeId !== null}
        title={t("paymentReceptionDeleteTitle")}
        description={t("paymentReceptionDeleteBody")}
        confirmLabel={t("paymentReceptionDelete")}
        cancelLabel={t("modalClose")}
        onCancel={() => setRemoveId(null)}
        onConfirm={() => {
          if (removeId === null) return;
          void apiRequest(`${endpoint({ clubId })}${removeId}/`, { method: "DELETE" })
            .then(() => load())
            .then(() => {
              setRemoveId(null);
              setSuccessMessage(t("paymentReceptionDeleted"));
            })
            .catch((error: unknown) => setErrorMessage(error instanceof Error ? error.message : t("paymentReceptionsLoadError")));
        }}
      />
    </div>
  );
}
