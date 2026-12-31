"use client";

import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { Scale } from "lucide-react";

import { AppShell, type AppNavItem } from "@/components/app-shell";

export function DisciplinaryDeskLayout({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const t = useTranslations("Disciplinary");
  const pathname = usePathname();
  const locale = pathname?.split("/")[1] || "en";
  const navItems: AppNavItem[] = [
    {
      id: "cases",
      href: `/${locale}/dashboard/disciplinary`,
      label: t("casesTitle"),
      icon: Scale,
      matchMode: "prefix",
    },
  ];
  return (
    <AppShell title={title} subtitle={subtitle} navItems={navItems}>
      {children}
    </AppShell>
  );
}
