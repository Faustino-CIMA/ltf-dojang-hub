"use client";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Plus, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";

import { EmptyState } from "@/components/club-admin/empty-state";
import { useStaleWhileLoading } from "@/components/ui/use-stale-list";
import { EntityTable } from "@/components/club-admin/entity-table";
import { LicenseCardRowActions } from "@/components/ltf-admin/license-card-row-actions";
import { LtfAdminLayout } from "@/components/ltf-admin/ltf-admin-layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  AppTextarea,
  ListActionsRow,
  ListToolbarPanel,
  ActionNotices
} from "@/components/ui/list-page-chrome";
import { Modal } from "@/components/ui/modal";
import { SidePanel } from "@/components/ui/side-panel";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiRequest } from "@/lib/api";
import { formatDisplayDateTime } from "@/lib/date-display";
import { getDashboardRouteForRole } from "@/lib/dashboard-routing";
import {
  CardTemplate,
  cloneCardTemplate,
  createCardTemplate,
  deleteCardTemplateSafely,
  exportCardTemplate,
  getCardTemplates,
  importCardTemplate,
  setDefaultCardTemplate,
  updateCardTemplate,
} from "@/lib/license-card-api";
import { duplicateTemplateName } from "@/lib/duplicate-template-name";

type AuthMeResponse = {
  role: string;
};

export default function LtfAdminLicenseCardsPage() {
  const t = useTranslations("LtfAdmin");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const [currentRole, setCurrentRole] = useState<string | null>(null);
  const [isRoleLoading, setIsRoleLoading] = useState(true);
  const [templates, setTemplates] = useState<CardTemplate[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [busyTemplateId, setBusyTemplateId] = useState<number | null>(null);

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newTemplateName, setNewTemplateName] = useState("");
  const [newTemplateDescription, setNewTemplateDescription] = useState("");
  const [isCreatingTemplate, setIsCreatingTemplate] = useState(false);
  const [isImportingTemplate, setIsImportingTemplate] = useState(false);
  const importFileInputRef = useRef<HTMLInputElement | null>(null);

  const [cloneSourceTemplate, setCloneSourceTemplate] = useState<CardTemplate | null>(null);
  const [cloneTemplateName, setCloneTemplateName] = useState("");
  const [cloneTemplateDescription, setCloneTemplateDescription] = useState("");
  const [isCloningTemplate, setIsCloningTemplate] = useState(false);
  const [deleteTargetTemplate, setDeleteTargetTemplate] = useState<CardTemplate | null>(null);
  const [deleteConfirmName, setDeleteConfirmName] = useState("");
  const [isDeletingTemplate, setIsDeletingTemplate] = useState(false);
  const [renameTargetTemplate, setRenameTargetTemplate] = useState<CardTemplate | null>(null);
  const [renameTemplateName, setRenameTemplateName] = useState("");
  const [isRenamingTemplate, setIsRenamingTemplate] = useState(false);

  const canManageTemplates = currentRole === "ltf_admin";
  const fallbackRoute = getDashboardRouteForRole(currentRole ?? "", locale) ?? `/${locale}/dashboard`;

  const loadTemplates = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const response = await getCardTemplates();
      setTemplates(response);
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsLoadError")
      );
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    let isMounted = true;
    const loadRole = async () => {
      setIsRoleLoading(true);
      try {
        const me = await apiRequest<AuthMeResponse>("/api/auth/me/");
        if (isMounted) {
          setCurrentRole(me.role);
        }
      } catch {
        if (isMounted) {
          setCurrentRole(null);
        }
      } finally {
        if (isMounted) {
          setIsRoleLoading(false);
        }
      }
    };
    void loadRole();
    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    if (!canManageTemplates) {
      return;
    }
    void loadTemplates();
  }, [canManageTemplates, loadTemplates]);

  const filteredTemplates = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();
    if (!normalizedQuery) {
      return templates;
    }
    return templates.filter((template) => {
      const latestVersion = template.latest_published_version;
      return (
        template.name.toLowerCase().includes(normalizedQuery) ||
        template.description.toLowerCase().includes(normalizedQuery) ||
        String(latestVersion?.version_number ?? "").includes(normalizedQuery)
      );
    });
  }, [searchQuery, templates]);
  const keptList = useStaleWhileLoading("ltf-license-cards", filteredTemplates, isLoading);

  const startCreateTemplate = () => {
    setErrorMessage(null);
    setSuccessMessage(null);
    setNewTemplateName("");
    setNewTemplateDescription("");
    setCloneSourceTemplate(null);
    setIsCreateModalOpen(true);
  };

  const submitCreateTemplate = async () => {
    const name = newTemplateName.trim();
    if (!name) {
      setErrorMessage(t("licenseCardsTemplateNameRequired"));
      return;
    }
    setIsCreatingTemplate(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await createCardTemplate({
        name,
        description: newTemplateDescription.trim(),
      });
      setIsCreateModalOpen(false);
      setNewTemplateName("");
      setNewTemplateDescription("");
      setSuccessMessage(t("licenseCardsTemplateCreated"));
      await loadTemplates();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateCreateError")
      );
    } finally {
      setIsCreatingTemplate(false);
    }
  };

  const handleExportTemplate = async (template: CardTemplate) => {
    setBusyTemplateId(template.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await exportCardTemplate(template.id);
      setSuccessMessage(t("licenseCardsTemplateExported"));
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateExportError")
      );
    } finally {
      setBusyTemplateId(null);
    }
  };

  const handleImportTemplateFile = async (file: File | null) => {
    if (!file) {
      return;
    }
    setIsImportingTemplate(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const text = await file.text();
      let payload: Record<string, unknown>;
      try {
        payload = JSON.parse(text) as Record<string, unknown>;
      } catch {
        setErrorMessage(t("licenseCardsTemplateImportInvalidFile"));
        return;
      }
      if (!payload || typeof payload !== "object" || payload.format !== "ltkdf.card-template") {
        setErrorMessage(t("licenseCardsTemplateImportInvalidFile"));
        return;
      }
      await importCardTemplate(payload);
      setSuccessMessage(t("licenseCardsTemplateImported"));
      await loadTemplates();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateImportError")
      );
    } finally {
      setIsImportingTemplate(false);
    }
  };

  const handleSetDefaultTemplate = async (template: CardTemplate) => {
    setBusyTemplateId(template.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await setDefaultCardTemplate(template.id);
      setSuccessMessage(t("licenseCardsTemplateSetDefaultSuccess"));
      await loadTemplates();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateSetDefaultError")
      );
    } finally {
      setBusyTemplateId(null);
    }
  };

  const startCloneTemplate = (template: CardTemplate) => {
    const name = duplicateTemplateName(template.name, templates.map((item) => item.name), (copyNumber) =>
      copyNumber === 1
        ? t("licenseCardsDuplicateName", { name: template.name })
        : t("licenseCardsDuplicateNameNumbered", { name: template.name, number: copyNumber }),
    );
    setBusyTemplateId(template.id);
    setErrorMessage(null);
    setSuccessMessage(null);
    void cloneCardTemplate(template.id, {
      name,
      description: template.description || "",
    })
      .then(() => {
        setSuccessMessage(t("licenseCardsTemplateCloned"));
        return loadTemplates();
      })
      .catch((error: unknown) => {
        setErrorMessage(error instanceof Error ? error.message : t("licenseCardsTemplateCloneError"));
      })
      .finally(() => setBusyTemplateId(null));
  };

  const submitCloneTemplate = async () => {
    if (!cloneSourceTemplate) {
      return;
    }
    const name = cloneTemplateName.trim();
    if (!name) {
      setErrorMessage(t("licenseCardsTemplateNameRequired"));
      return;
    }
    setIsCloningTemplate(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await cloneCardTemplate(cloneSourceTemplate.id, {
        name,
        description: cloneTemplateDescription.trim(),
      });
      setCloneSourceTemplate(null);
      setCloneTemplateName("");
      setCloneTemplateDescription("");
      setSuccessMessage(t("licenseCardsTemplateCloned"));
      await loadTemplates();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateCloneError")
      );
    } finally {
      setIsCloningTemplate(false);
    }
  };

  const startRenameTemplate = (template: CardTemplate) => {
    setErrorMessage(null);
    setSuccessMessage(null);
    setRenameTargetTemplate(template);
    setRenameTemplateName(template.name);
  };

  const closeRenameTemplate = () => {
    if (isRenamingTemplate) {
      return;
    }
    setRenameTargetTemplate(null);
    setRenameTemplateName("");
  };

  const submitRenameTemplate = async () => {
    if (!renameTargetTemplate) {
      return;
    }
    const name = renameTemplateName.trim();
    if (!name) {
      setErrorMessage(t("licenseCardsTemplateNameRequired"));
      return;
    }
    setIsRenamingTemplate(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      await updateCardTemplate(renameTargetTemplate.id, { name });
      setRenameTargetTemplate(null);
      setRenameTemplateName("");
      setSuccessMessage(t("licenseCardsTemplateRenamed"));
      await loadTemplates();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateRenameError")
      );
    } finally {
      setIsRenamingTemplate(false);
    }
  };

  const startDeleteTemplate = (template: CardTemplate) => {
    setErrorMessage(null);
    setSuccessMessage(null);
    setDeleteTargetTemplate(template);
    setDeleteConfirmName("");
  };

  const closeDeleteTemplateModal = () => {
    if (isDeletingTemplate) {
      return;
    }
    setDeleteTargetTemplate(null);
    setDeleteConfirmName("");
  };

  const isDeleteConfirmNameValid = deleteTargetTemplate
    ? deleteConfirmName.trim() === deleteTargetTemplate.name
    : false;

  const submitDeleteTemplate = async () => {
    if (!deleteTargetTemplate) {
      return;
    }
    if (!isDeleteConfirmNameValid) {
      setErrorMessage(t("licenseCardsTemplateDeleteConfirmNameMismatchError"));
      return;
    }
    setIsDeletingTemplate(true);
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const result = await deleteCardTemplateSafely(deleteTargetTemplate.id, {
        confirm_name: deleteConfirmName.trim(),
        mode: "auto",
      });
      setDeleteTargetTemplate(null);
      setDeleteConfirmName("");
      if (result.deleted) {
        setSuccessMessage(
          t("licenseCardsTemplateDeleteHardSuccess", { name: result.template_name })
        );
      } else if (result.reassigned_default_template_id) {
        setSuccessMessage(
          t("licenseCardsTemplateDeleteSoftReassignedSuccess", { name: result.template_name })
        );
      } else {
        setSuccessMessage(
          t("licenseCardsTemplateDeleteSoftSuccess", { name: result.template_name })
        );
      }
      await loadTemplates();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("licenseCardsTemplateDeleteError")
      );
    } finally {
      setIsDeletingTemplate(false);
    }
  };

  if (isRoleLoading) {
    return (
      <LtfAdminLayout title={t("licenseCardsTitle")} subtitle={t("licenseCardsSubtitle")}>
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      </LtfAdminLayout>
    );
  }

  if (!canManageTemplates) {
    return (
      <LtfAdminLayout title={t("licenseCardsTitle")} subtitle={t("licenseCardsSubtitle")}>
        <EmptyState
          title={t("licenseCardsAccessDeniedTitle")}
          description={t("licenseCardsAccessDeniedSubtitle")}
        />
        <div className="mt-4">
          <Button asChild variant="outline">
            <Link href={fallbackRoute}>{t("licenseCardsAccessDeniedBackAction")}</Link>
          </Button>
        </div>
      </LtfAdminLayout>
    );
  }

  return (
    <LtfAdminLayout title={t("licenseCardsTitle")} subtitle={t("licenseCardsSubtitle")}>
      <ActionNotices error={errorMessage} success={successMessage} onDismiss={() => { setErrorMessage(null); setSuccessMessage(null); }} />

      <div className="space-y-3">
        <div className="flex flex-col gap-3">
          <ListToolbarPanel
            search={
              <Input
                className="w-full max-w-sm"
                placeholder={t("licenseCardsSearchPlaceholder")}
                aria-label={t("licenseCardsSearchPlaceholder")}
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
              />
            }
          />
          <ListActionsRow
            actions={
              <>
                <Button variant="primary" onClick={startCreateTemplate}>
                  <Plus className="size-4" aria-hidden />
                  {t("licenseCardsCreateAction")}
                </Button>
                <Button
                  variant="outline"
                  disabled={isImportingTemplate}
                  onClick={() => importFileInputRef.current?.click()}
                >
                  <Upload className="size-4" aria-hidden />
                  {isImportingTemplate
                    ? t("licenseCardsImportingTemplateAction")
                    : t("licenseCardsImportAction")}
                </Button>
                <input
                  ref={importFileInputRef}
                  type="file"
                  accept="application/json,.json"
                  className="hidden"
                  onChange={(event) => {
                    void handleImportTemplateFile(event.target.files?.[0] ?? null);
                    event.target.value = "";
                  }}
                />
              </>
            }
          />
        </div>

        {keptList.showSkeleton ? (
          <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
        ) : keptList.rows.length === 0 ? (
          <EmptyState
            title={t("licenseCardsEmptyTitle")}
            description={t("licenseCardsEmptySubtitle")}
          />
        ) : (
          <EntityTable
            columns={[
              { key: "name", header: t("licenseCardsTemplateNameLabel") },
              {
                key: "description",
                header: t("licenseCardsTemplateDescriptionLabel"),
                render: (template: CardTemplate) => template.description || "-",
              },
              {
                key: "latest_published_version",
                header: t("licenseCardsLatestPublishedLabel"),
                render: (template: CardTemplate) => {
                  if (!template.latest_published_version) {
                    return t("licenseCardsNoPublishedVersion");
                  }
                  return t("licenseCardsLatestPublishedVersionSummary", {
                    version: template.latest_published_version.version_number,
                    time: formatDisplayDateTime(template.latest_published_version.published_at),
                  });
                },
              },
              {
                key: "status",
                header: t("statusLabel"),
                render: (template: CardTemplate) => (
                  <div className="flex flex-wrap gap-2">
                    {template.is_default ? (
                      <StatusBadge
                        label={t("licenseCardsStatusDefault")}
                        tone="success"
                      />
                    ) : null}
                    <StatusBadge
                      label={
                        template.is_active
                          ? t("licenseCardsStatusActive")
                          : t("licenseCardsStatusInactive")
                      }
                      tone={template.is_active ? "info" : "neutral"}
                    />
                    <StatusBadge
                      label={
                        template.latest_published_version
                          ? t("licenseCardsStatusHasPublished")
                          : t("licenseCardsStatusNoPublished")
                      }
                      tone={template.latest_published_version ? "success" : "warning"}
                    />
                  </div>
                ),
              },
              {
                key: "actions",
                header: t("actionsLabel"),
                render: (template: CardTemplate) => (
                  <LicenseCardRowActions
                    isDefault={template.is_default}
                    busy={busyTemplateId === template.id}
                    labels={{
                      menu: common("rowActionsLabel"),
                      openDesigner: t("licenseCardsOpenDesignerAction"),
                      setDefault: t("licenseCardsSetDefaultAction"),
                      alreadyDefault: t("licenseCardsStatusDefault"),
                      rename: t("licenseCardsRenameAction"),
                      clone: t("licenseCardsCloneAction"),
                      export: t("licenseCardsExportAction"),
                      exporting: t("licenseCardsExportingAction"),
                      delete: t("licenseCardsDeleteTemplateAction"),
                    }}
                    onOpenDesigner={() => {
                      router.push(
                        `/${locale}/dashboard/ltf/license-cards/${template.id}/designer`
                      );
                    }}
                    onSetDefault={() => {
                      void handleSetDefaultTemplate(template);
                    }}
                    onRename={() => startRenameTemplate(template)}
                    onClone={() => startCloneTemplate(template)}
                    onExport={() => void handleExportTemplate(template)}
                    onDelete={() => startDeleteTemplate(template)}
                  />
                ),
              },
            ]}
            rows={keptList.rows}
            onRowClick={(template) => {
              router.push(`/${locale}/dashboard/ltf/license-cards/${template.id}/designer`);
            }}
          />
        )}
      </div>

      <SidePanel
        open={isCreateModalOpen || Boolean(cloneSourceTemplate)}
        title={cloneSourceTemplate ? t("licenseCardsCloneModalTitle") : t("licenseCardsCreateModalTitle")}
        description={cloneSourceTemplate ? t("licenseCardsCloneModalSubtitle") : t("licenseCardsCreateModalSubtitle")}
        closeLabel={common("modalClose")}
        onClose={() => {
          if (isCreatingTemplate || isCloningTemplate) {
            return;
          }
          setIsCreateModalOpen(false);
          setCloneSourceTemplate(null);
        }}
        footer={
          <>
            <Button
              type="button"
              disabled={isCreatingTemplate || isCloningTemplate}
              onClick={() => void (cloneSourceTemplate ? submitCloneTemplate() : submitCreateTemplate())}
            >
              {cloneSourceTemplate
                ? isCloningTemplate
                  ? t("licenseCardsCloningTemplateAction")
                  : t("licenseCardsCloneAction")
                : isCreatingTemplate
                  ? t("licenseCardsCreatingTemplateAction")
                  : t("licenseCardsCreateAction")}
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="space-y-2">
            <Label htmlFor="card-template-name" required>{t("licenseCardsTemplateNameLabel")}</Label>
            <Input
              id="card-template-name"
              placeholder={t("licenseCardsTemplateNamePlaceholder")}
              value={cloneSourceTemplate ? cloneTemplateName : newTemplateName}
              onChange={(event) =>
                cloneSourceTemplate
                  ? setCloneTemplateName(event.target.value)
                  : setNewTemplateName(event.target.value)
              }
              disabled={isCreatingTemplate || isCloningTemplate}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="card-template-description">{t("licenseCardsTemplateDescriptionLabel")}</Label>
            <AppTextarea
              id="card-template-description"
              placeholder={t("licenseCardsTemplateDescriptionPlaceholder")}
              value={cloneSourceTemplate ? cloneTemplateDescription : newTemplateDescription}
              onChange={(event) =>
                cloneSourceTemplate
                  ? setCloneTemplateDescription(event.target.value)
                  : setNewTemplateDescription(event.target.value)
              }
              rows={4}
              disabled={isCreatingTemplate || isCloningTemplate}
            />
          </div>
        </div>
      </SidePanel>

      <SidePanel
        open={Boolean(renameTargetTemplate)}
        title={t("licenseCardsRenameModalTitle")}
        description={t("licenseCardsRenameModalSubtitle")}
        closeLabel={common("modalClose")}
        onClose={closeRenameTemplate}
        footer={
          <Button
            type="button"
            disabled={isRenamingTemplate}
            onClick={() => void submitRenameTemplate()}
          >
            {isRenamingTemplate
              ? t("licenseCardsRenamingTemplateAction")
              : t("licenseCardsRenameAction")}
          </Button>
        }
      >
        <div className="space-y-2">
          <Label htmlFor="card-template-rename-name" required>
            {t("licenseCardsTemplateNameLabel")}
          </Label>
          <Input
            id="card-template-rename-name"
            maxLength={120}
            placeholder={t("licenseCardsTemplateNamePlaceholder")}
            value={renameTemplateName}
            onChange={(event) => setRenameTemplateName(event.target.value)}
            disabled={isRenamingTemplate}
          />
        </div>
      </SidePanel>

      <Modal
        title={t("licenseCardsDeleteModalTitle")}
        description={t("licenseCardsDeleteModalSubtitle")}
        isOpen={Boolean(deleteTargetTemplate)}
        onClose={closeDeleteTemplateModal}
      >
        <div className="grid gap-4">
          <p className="text-sm text-muted">
            {t("licenseCardsDeleteModalConfirmHint", {
              name: deleteTargetTemplate?.name ?? "",
            })}
          </p>
          <Input
            placeholder={t("licenseCardsDeleteModalConfirmPlaceholder")}
            value={deleteConfirmName}
            onChange={(event) => setDeleteConfirmName(event.target.value)}
            disabled={isDeletingTemplate}
          />
          <div className="flex items-center gap-3">
            <Button
              variant="destructive"
              disabled={isDeletingTemplate || !isDeleteConfirmNameValid}
              onClick={() => void submitDeleteTemplate()}
            >
              {isDeletingTemplate
                ? t("licenseCardsDeletingTemplateAction")
                : t("licenseCardsDeleteTemplateAction")}
            </Button>
          </div>
        </div>
      </Modal>
    </LtfAdminLayout>
  );
}
