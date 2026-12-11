"use client";

import type { ComponentProps } from "react";
import { useTranslations } from "next-intl";

import { Label } from "@/components/ui/label";

export function RequiredAsterisk() {
  return (
    <span aria-hidden="true" className="text-foreground">
      {" *"}
    </span>
  );
}

export function FieldLabel({
  required = false,
  children,
  ...props
}: ComponentProps<typeof Label> & { required?: boolean }) {
  return (
    <span className="inline-flex items-baseline">
      <Label {...props}>{children}</Label>
      {required ? <RequiredAsterisk /> : null}
    </span>
  );
}

export function JoinRequiredLegend() {
  const t = useTranslations("Join");
  return <p className="text-sm text-foreground">{t("requiredLegend")}</p>;
}
