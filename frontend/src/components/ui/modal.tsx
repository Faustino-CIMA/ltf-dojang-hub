"use client";

import { useTranslations } from "next-intl";

type ModalProps = {
  title: string;
  description?: string;
  isOpen: boolean;
  onClose: () => void;
  children: React.ReactNode;
  wide?: boolean;
};

export function Modal({ title, description, isOpen, onClose, children, wide = false }: ModalProps) {
  const t = useTranslations("Common");

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-[var(--modal-backdrop)]">
      <div className="flex min-h-full items-center justify-center px-4 py-6">
      <div className={`w-full ${wide ? "max-w-4xl" : "max-w-xl"} rounded-[var(--radius-modal)] border border-[var(--border)] bg-[var(--surface)] p-4 text-[var(--surface-foreground)] shadow-[var(--shadow-float)]`}>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold text-[var(--foreground)]">{title}</h2>
            {description ? <p className="mt-2 text-sm text-[var(--muted)]">{description}</p> : null}
          </div>
          <button
            className="inline-flex min-h-[var(--control-height)] min-w-[var(--control-height)] shrink-0 items-center justify-center rounded-[var(--radius-form)] text-sm font-medium text-[var(--muted)] transition-colors hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]"
            type="button"
            onClick={onClose}
          >
            <span className="sr-only">{t("modalClose")}</span>
            <span aria-hidden className="text-lg leading-none">
              ×
            </span>
          </button>
        </div>
        <div className="mt-6">{children}</div>
      </div>
      </div>
    </div>
  );
}
