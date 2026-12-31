"use client";

import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { useContext, useEffect, useMemo, useState } from "react";

import { apiRequest } from "@/lib/api";
import {
  ArrowLeftRight,
  CalendarDays,
  Award,
  Timer,
  Trophy,
  UsersRound,
  Boxes,
  FileText,
  Files,
  Database,
  IdCard,
  LayoutDashboard,
  Printer,
  Settings,
  Package,
  ShoppingCart,
  Sparkles,
  Scale,
  Users,
  Wallet,
} from "lucide-react";

import { IncomingTransferNotice } from "@/components/club-admin/incoming-transfer-notice";
import { EventReminderToasts } from "@/components/events/event-reminder-toasts";
import { useCalendarAttention } from "@/components/events/use-calendar-attention";
import { ClubTrainingTabs } from "@/components/club-admin/club-training-tabs";
import { useClubSelection } from "@/components/club-selection-provider";
import { AppShell, resolveActiveId, type AppNavItem } from "@/components/app-shell";
import { DashboardHeaderSync, DashboardShellContext, useDashboardPageHeader } from "@/components/dashboard-shell-context";
import { readActiveDeskHeader } from "@/lib/active-desk";
import { clubSidebarGroup } from "@/lib/sidebar-groups";
import {
  CLUB_MANAGEMENT_MODULE_ID,
  COMPETITION_MODULE_ID,
  EVENT_CALENDAR_MODULE_ID,
  getModuleStatus,
  isClubModuleAssigned,
  PREVIEW_MODULE_ID,
  type ModuleStatus,
} from "@/lib/modules-api";
import { clubNavKeeps, useClubFeatures, useFederationFeatures } from "@/lib/feature-flags";
import { getClubDisciplinaryAccess } from "@/lib/disciplinary-api";

type ClubAdminLayoutProps = {
  title?: string;
  subtitle?: string;
  hintSubtitle?: boolean;
  children: React.ReactNode;
  persistent?: boolean;
};

type NavMatchMode = "exact" | "prefix";

type ClubNavDef = Readonly<{
  id: string;
  routePath: string;
  labelKey:
    | "navOverview"
    | "navMembers"
    | "navData"
    | "navLicenses"
    | "navPrintJobs"
    | "navPrinting"
    | "navOrders"
    | "navModules"
    | "navInvoices"
    | "navFinance"
    | "navTransfers"
    | "navPrinterProfiles"
    | "navDocuments"
    | "navPreview"
    | "navCalendar"
    | "navFamilies"
    | "navShop"
    | "navTraining"
    | "navPromotion"
    | "navTeams"
    | "navDisciplinary";
  matchMode: NavMatchMode;
  icon: AppNavItem["icon"];
}>;

const CLUB_NAV_DEFINITIONS: readonly ClubNavDef[] = Object.freeze([
  Object.freeze({
    id: "overview",
    routePath: "dashboard/club",
    labelKey: "navOverview",
    matchMode: "exact",
    icon: LayoutDashboard,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "members",
    routePath: "dashboard/club/members",
    labelKey: "navMembers",
    matchMode: "prefix",
    icon: Users,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "data",
    routePath: "dashboard/club/data",
    labelKey: "navData",
    matchMode: "prefix",
    icon: Database,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "licenses",
    routePath: "dashboard/club/licenses",
    labelKey: "navLicenses",
    matchMode: "prefix",
    icon: IdCard,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "printing",
    routePath: "dashboard/club/print-jobs",
    labelKey: "navPrinting",
    matchMode: "prefix",
    icon: Printer,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "finance",
    routePath: "dashboard/club/invoices",
    labelKey: "navFinance",
    matchMode: "prefix",
    icon: Wallet,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "orders",
    routePath: "dashboard/club/orders",
    labelKey: "navOrders",
    matchMode: "prefix",
    icon: ShoppingCart,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "invoices",
    routePath: "dashboard/club/invoices",
    labelKey: "navInvoices",
    matchMode: "prefix",
    icon: FileText,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "modules",
    routePath: "dashboard/club/modules",
    labelKey: "navModules",
    matchMode: "prefix",
    icon: Boxes,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "transfers",
    routePath: "dashboard/club/transfers",
    labelKey: "navTransfers",
    matchMode: "prefix",
    icon: ArrowLeftRight,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "calendar",
    routePath: "dashboard/club/calendar",
    labelKey: "navCalendar",
    matchMode: "prefix",
    icon: CalendarDays,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "families",
    routePath: "dashboard/club/families",
    labelKey: "navFamilies",
    matchMode: "prefix",
    icon: UsersRound,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "training",
    routePath: "dashboard/club/training",
    labelKey: "navTraining",
    matchMode: "prefix",
    icon: Timer,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "teams",
    routePath: "dashboard/club/teams",
    labelKey: "navTeams",
    matchMode: "prefix",
    icon: Trophy,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "promotion",
    routePath: "dashboard/club/promotion",
    labelKey: "navPromotion",
    matchMode: "prefix",
    icon: Award,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "shop",
    routePath: "dashboard/club/shop",
    labelKey: "navShop",
    matchMode: "prefix",
    icon: Package,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "preview",
    routePath: "dashboard/club/preview",
    labelKey: "navPreview",
    matchMode: "prefix",
    icon: Sparkles,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "documents",
    routePath: "dashboard/club/documents",
    labelKey: "navDocuments",
    matchMode: "prefix",
    icon: Files,
  } satisfies ClubNavDef),
  Object.freeze({
    id: "disciplinary",
    routePath: "dashboard/club/disciplinary",
    labelKey: "navDisciplinary",
    matchMode: "prefix",
    icon: Scale,
  } satisfies ClubNavDef),
]);

const CLUB_GROUP_RANK: Record<string, number> = {
  club: 0,
  clubManagement: 1,
  competition: 2,
  calendar: 3,
  preview: 4,
};

function ClubAdminShell({ title = "", subtitle, hintSubtitle, children }: ClubAdminLayoutProps) {
  const pageHeader = useDashboardPageHeader({ title, subtitle, hintSubtitle });
  const t = useTranslations("ClubAdmin");
  const common = useTranslations("Common");
  const pathname = usePathname();
  const locale = pathname?.split("/")[1] || "en";
  const { selectedClubId } = useClubSelection();
  const [role, setRole] = useState<string | null>(null);
  const [modules, setModules] = useState<ModuleStatus | null>(null);
  const [deskHeader, setDeskHeader] = useState<string | null>(null);
  const [canReadDisciplinaryCases, setCanReadDisciplinaryCases] = useState(false);
  const clubFeatures = useClubFeatures(selectedClubId);
  const clubsMayPrint = useFederationFeatures().allow_clubs_print_license_cards;

  useEffect(() => {
    let cancelled = false;
    apiRequest<{ role: string }>("/api/auth/me/")
      .then((me) => {
        if (!cancelled) setRole(me.role);
      })
      .catch(() => {
        if (!cancelled) setRole(null);
      });
    getModuleStatus()
      .then((status) => {
        if (!cancelled) setModules(status);
      })
      .catch(() => {
        if (!cancelled) setModules(null);
      });
    getClubDisciplinaryAccess()
      .then((access) => {
        if (!cancelled) setCanReadDisciplinaryCases(Boolean(access.can_read_cases));
      })
      .catch(() => {
        if (!cancelled) setCanReadDisciplinaryCases(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const read = () => {
      setDeskHeader(readActiveDeskHeader());
      getClubDisciplinaryAccess()
        .then((access) => setCanReadDisciplinaryCases(Boolean(access.can_read_cases)))
        .catch(() => setCanReadDisciplinaryCases(false));
    };
    read();
    window.addEventListener("desk-changed", read);
    return () => window.removeEventListener("desk-changed", read);
  }, []);

  const previewAssigned = isClubModuleAssigned(modules, PREVIEW_MODULE_ID, selectedClubId);
  const calendarAssigned = isClubModuleAssigned(modules, EVENT_CALENDAR_MODULE_ID, selectedClubId);
  const clubMgmtAssigned = isClubModuleAssigned(modules, CLUB_MANAGEMENT_MODULE_ID, selectedClubId);
  const competitionAssigned = isClubModuleAssigned(modules, COMPETITION_MODULE_ID, selectedClubId);
  const calendarAttention = useCalendarAttention({
    enabled: calendarAssigned,
    scope: "club",
    clubId: selectedClubId,
  });

  const navItems = useMemo<AppNavItem[]>(
    () =>
      CLUB_NAV_DEFINITIONS.filter((def) => {
        if (!clubNavKeeps(def.id, clubFeatures, clubsMayPrint)) return false;
        if (def.id === "data") return role != null && role !== "coach";
        if (def.id === "preview") return role === "club_admin" && previewAssigned;
        if (def.id === "calendar") return calendarAssigned;
        if (def.id === "families" || def.id === "shop") return role === "club_admin" && clubMgmtAssigned;
        if (def.id === "training" || def.id === "promotion") return (role === "club_admin" || role === "coach") && clubMgmtAssigned;
        if (def.id === "teams") return (role === "club_admin" || role === "coach") && competitionAssigned;
        if (def.id === "finance") return role === "club_admin" && clubMgmtAssigned;
        if (def.id === "modules") return role === "club_admin";
        if (def.id === "disciplinary") return role === "club_admin" && canReadDisciplinaryCases;
        if (def.id === "orders" || def.id === "invoices") return !clubMgmtAssigned;
        if (def.id === "documents") {
          if (!clubMgmtAssigned) return false;
          if (role === "club_admin" || role === "coach") return true;
          return Boolean(deskHeader && (deskHeader.startsWith("club_admin:") || deskHeader.startsWith("coach:")));
        }
        return true;
      }).map((def, index) => {
        const group = clubSidebarGroup(def.id);
        return {
          index,
          item: {
            id: def.id,
            href: `/${locale}/${def.routePath}`,
            label: t(def.labelKey),
            icon: def.icon,
            matchMode: def.matchMode,
            group: group ? { id: group.id, label: common(group.labelKey) } : undefined,
            ...(def.id === "calendar" ? calendarAttention : {}),
            extraMatchHrefs:
              def.id === "finance"
                ? [
                    `/${locale}/dashboard/club/orders`,
                    `/${locale}/dashboard/club/invoices`,
                    `/${locale}/dashboard/club/payments`,
                    `/${locale}/dashboard/club/income`,
                    `/${locale}/dashboard/club/expenses`,
                    `/${locale}/dashboard/club/reports`,
                    `/${locale}/dashboard/club/billing`,
                    ...(clubFeatures.subsidies ? [`/${locale}/dashboard/club/subsidies`] : []),
                  ]
                : undefined,
          },
        };
      })
      .sort((left, right) => {
        const leftRank = left.item.group ? (CLUB_GROUP_RANK[left.item.group.id] ?? 9) : 10;
        const rightRank = right.item.group ? (CLUB_GROUP_RANK[right.item.group.id] ?? 9) : 10;
        return leftRank - rightRank || left.index - right.index;
      })
      .map((entry) => entry.item),
    [calendarAssigned, calendarAttention, canReadDisciplinaryCases, clubFeatures, clubMgmtAssigned, clubsMayPrint, common, competitionAssigned, deskHeader, locale, previewAssigned, role, t]
  );

  const pinnedItem = useMemo<AppNavItem | undefined>(() => {
    if (role == null || role === "coach") {
      return undefined;
    }
    return {
      id: "settings",
      href: `/${locale}/dashboard/club/settings`,
      label: common("navSettingsHub"),
      icon: Settings,
      matchMode: "prefix",
      extraMatchHrefs: [
        `/${locale}/dashboard/club/fees`,
        `/${locale}/dashboard/club/printer-profiles`,
        `/${locale}/dashboard/club/admins`,
        `/${locale}/dashboard/club/committee`,
      ],
    };
  }, [common, locale, role]);

  const isTraining = pathname?.includes("/dashboard/club/training");
  const activeItems = pinnedItem ? [...navItems, pinnedItem] : navItems;
  const activeLabel = activeItems.find((item) => item.id === resolveActiveId(pathname, activeItems))?.label ?? "";
  const titleText = pageHeader.title || activeLabel;
  const isWelcome = pathname === `/${locale}/dashboard/club`;

  return (
    <DashboardShellContext.Provider value={pageHeader.shell}>
      <AppShell title={titleText} subtitle={pageHeader.subtitle} hintSubtitle={pageHeader.hintSubtitle} navItems={navItems} pinnedItem={pinnedItem} tone={isWelcome ? "overview" : "default"}>
        <IncomingTransferNotice />
        {role === "club_admin" && calendarAssigned ? <EventReminderToasts /> : null}
        {isTraining ? (
          <div className="space-y-3">
            <ClubTrainingTabs />
            {children}
          </div>
        ) : (
          children
        )}
      </AppShell>
    </DashboardShellContext.Provider>
  );
}

export function ClubAdminLayout({ title = "", subtitle, hintSubtitle, children, persistent = false }: ClubAdminLayoutProps) {
  const shell = useDashboardShellContext();
  if (persistent || !shell) {
    return (
      <ClubAdminShell title={title} subtitle={subtitle} hintSubtitle={hintSubtitle}>
        {children}
      </ClubAdminShell>
    );
  }
  return (
    <DashboardHeaderSync title={title} subtitle={subtitle} hintSubtitle={hintSubtitle}>
      {children}
    </DashboardHeaderSync>
  );
}

function useDashboardShellContext() {
  return useContext(DashboardShellContext);
}
