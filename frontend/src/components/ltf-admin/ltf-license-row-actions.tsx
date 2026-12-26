"use client";

import { Download, Pencil, Printer, Trash2, Undo2 } from "lucide-react";

import { RowActionMenu } from "@/components/ui/row-action-menu";
import type { MenuAction } from "@/components/ui/action-menu";

type LtfLicenseRowActionsProps = {
  menuLabel: string;
  editLabel: string;
  printLabel: string;
  downloadLabel: string;
  deleteLabel: string;
  cancelLabel?: string;
  canDelete?: boolean;
  canRequestCancellation?: boolean;
  onEdit: () => void;
  onPrint: () => void;
  onDownload: () => void;
  onDelete: () => void;
  onRequestCancellation?: () => void;
};

export function LtfLicenseRowActions({
  menuLabel,
  editLabel,
  printLabel,
  downloadLabel,
  deleteLabel,
  cancelLabel,
  canDelete = true,
  canRequestCancellation = false,
  onEdit,
  onPrint,
  onDownload,
  onDelete,
  onRequestCancellation,
}: LtfLicenseRowActionsProps) {
  const actions: MenuAction[] = [
    { key: "edit", icon: <Pencil aria-hidden />, label: editLabel, onSelect: onEdit },
    { key: "print", icon: <Printer aria-hidden />, label: printLabel, onSelect: onPrint },
    { key: "download", icon: <Download aria-hidden />, label: downloadLabel, onSelect: onDownload },
  ];
  if (canRequestCancellation && onRequestCancellation && cancelLabel) {
    actions.push({
      key: "cancel",
      icon: <Undo2 aria-hidden />,
      label: cancelLabel,
      onSelect: onRequestCancellation,
    });
  }
  if (canDelete) {
    actions.push({
      key: "delete",
      icon: <Trash2 aria-hidden />,
      label: deleteLabel,
      destructive: true,
      onSelect: onDelete,
    });
  }
  return <RowActionMenu label={menuLabel} actions={actions} />;
}
