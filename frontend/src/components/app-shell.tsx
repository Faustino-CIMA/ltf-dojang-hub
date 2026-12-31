"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ComponentType } from "react";
import { useLocale, useTranslations } from "next-intl";
import type { LucideIcon } from "lucide-react";
import { CircleHelp, Menu, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";

import { apiRequest } from "@/lib/api";
import {
  activateOpsDesk,
  clearOpsServerSync,
  defaultDesk,
  deskHeaderValue,
  displayedDeskHeader,
  grantForPath,
  markOpsServerSyncPending,
  opsServerSyncPending,
  pathNeedsDesk,
  planOpsDeskAlign,
  readActiveDeskHeader,
  rememberActiveDesk,
  rememberDeskLevel,
  clearActiveDesk,
  shouldAskDeskSwitch,
  type DeskChoice,
} from "@/lib/active-desk";
import { logout, selectDesk } from "@/lib/auth-api";
import { clearToken, getToken, type MfaStatus } from "@/lib/auth";
import { MfaSecurityPanel } from "@/components/mfa-security-panel";
import { AuthApiError, presentAuthError } from "@/lib/auth-errors";
import { getDashboardRouteForRole, routeForDesk, showFederationDashboardLink } from "@/lib/dashboard-routing";
import { showLegacyClubPicker, switchNeedsConfirm } from "@/lib/desk-switch";
import { DeskAccessContext } from "@/components/desk-access";
import { AdminNoticeBell } from "@/components/members/picture-review-panel";
import { ViewOnlyScope } from "@/components/view-only-scope";
import { DeskSwitchAsk, DeskSwitcher, deskLabel } from "@/components/desk-switcher";
import { InfoHint } from "@/components/ui/info-hint";
import { SidebarLabelTip } from "@/components/sidebar-label";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  ALL_CLUBS_SELECT_VALUE,
  allowsAllClubsSelection,
  persistSelectedClubId,
  resolveAssignedClubId,
  shouldShowClubSelector,
  useClubSelection,
} from "@/components/club-selection-provider";
import { AppVersionLink } from "@/components/app-version-link";
import { ClubSwitcher } from "@/components/club-switcher";
import { HeaderMoreMenu } from "@/components/header-more-menu";
import { Button } from "@/components/ui/button";
import { FloatingNotice, PageNotice } from "@/components/ui/list-page-chrome";
import { playMfaCelebration } from "@/lib/mfa-celebration";
import { deskHasGuide, GUIDE_RUN_KEY, parseGuideRun, type GuideRun } from "@/lib/guide-run";
import { cn } from "@/lib/utils";

export type AppNavGroup = {
  id: string;
  label: string;
};

export type AppNavItem = {
  id: string;
  href: string;
  label: string;
  icon: LucideIcon;
  matchMode: "exact" | "prefix";
  extraMatchHrefs?: string[];
  group?: AppNavGroup;
  badgeCount?: number;
  badgeNew?: string;
};

const SIDEBAR_COLLAPSED_KEY = "ltf-sidebar-collapsed";
const HELP_HINT_KEY = "ltf.helpHintDismissed";

type HelpPanelProps = {
  locale: string;
  desk: string | null;
  pathname: string;
  onClose: () => void;
  onStartGuide: (id: string) => void;
};

type GuideLayerProps = {
  desk: string | null;
  pathname: string;
  run: GuideRun;
  onRunChange: (run: GuideRun) => void;
  onExit: () => void;
  onOpenManual: () => void;
};

type AppShellProps = {
  title: string;
  subtitle?: string;
  hintSubtitle?: boolean;
  navItems: AppNavItem[];
  pinnedItem?: AppNavItem;
  children: React.ReactNode;
  variant?: "default" | "workspace";
  tone?: "default" | "brand" | "overview";
};

type AuthMeResponse = {
  username: string;
  first_name: string;
  role: string;
  is_superuser?: boolean;
  demo_mode?: boolean;
  home_club_id?: number | null;
  desks?: DeskChoice[];
  last_desk?: { desk: string; level: string; club_id: number | null } | null;
  mfa?: MfaStatus;
};

function SwitchRefusal({
  message,
  setupLabel,
  onSetup,
}: {
  message: string;
  setupLabel: string;
  onSetup: () => void;
}) {
  const shown = presentAuthError(message);
  const offerSetup = shown.code === "mfa_enrol_required" || shown.code === "mfa_required" || shown.code === "mfa_recovery_required";
  return (
    <div className="space-y-3">
      <PageNotice tone={shown.tone}>{shown.text}</PageNotice>
      {offerSetup ? (
        <Button type="button" variant="primary" onClick={onSetup}>
          {setupLabel}
        </Button>
      ) : null}
    </div>
  );
}

function daysUntil(until: string): number {
  const end = new Date(`${until.slice(0, 10)}T00:00:00`);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.max(0, Math.round((end.getTime() - today.getTime()) / 86400000));
}

function pathMatches(pathname: string, href: string, matchMode: AppNavItem["matchMode"]) {
  if (matchMode === "exact") {
    return pathname === href;
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

function itemMatches(pathname: string, item: AppNavItem) {
  if (pathMatches(pathname, item.href, item.matchMode)) {
    return true;
  }
  return (item.extraMatchHrefs ?? []).some((href) => pathMatches(pathname, href, "prefix"));
}

export function resolveActiveId(pathname: string | null, items: AppNavItem[]) {
  if (!pathname) {
    return null;
  }
  let best: AppNavItem | null = null;
  for (const item of items) {
    if (!itemMatches(pathname, item)) {
      continue;
    }
    const score = Math.max(
      item.href.length,
      ...(item.extraMatchHrefs ?? []).map((href) => href.length),
    );
    if (!best || score > Math.max(best.href.length, ...(best.extraMatchHrefs ?? []).map((href) => href.length))) {
      best = item;
    }
  }
  return best?.id ?? null;
}

export function AppShell({ title, subtitle, hintSubtitle = false, navItems, pinnedItem, children, variant = "default", tone = "default" }: AppShellProps) {
  const t = useTranslations("Common");
  const authCopy = useTranslations("Auth");
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const [navOpen, setNavOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [collapseReady, setCollapseReady] = useState(false);
  const [me, setMe] = useState<AuthMeResponse | null>(null);
  const [activeHeader, setActiveHeader] = useState<string | null>(null);
  const [pendingDesk, setPendingDesk] = useState<DeskChoice | null>(null);
  const [securityOpen, setSecurityOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [HelpView, setHelpView] = useState<ComponentType<HelpPanelProps> | null>(null);
  const [helpHintDismissed, setHelpHintDismissed] = useState(true);
  const [guideRun, setGuideRun] = useState<GuideRun | null>(null);
  const [guideReady, setGuideReady] = useState(false);
  const [GuideView, setGuideView] = useState<ComponentType<GuideLayerProps> | null>(null);
  const [enrolToast, setEnrolToast] = useState(false);
  const [recoveryLeft, setRecoveryLeft] = useState<number | null>(null);
  const stopCelebration = useRef<(() => void) | null>(null);
  const enrolToastTimer = useRef<number | null>(null);
  const deskChosenHere = useRef(false);
  const opsAligned = useRef(false);
  const [switchNotice, setSwitchNotice] = useState<string | null>(null);
  const suppressAsk = useRef(false);
  const { clubs, selectedClubId, setSelectedClubId } = useClubSelection();
  const allowAllClubs = allowsAllClubsSelection(pathname);
  const visibleClubId = resolveAssignedClubId(clubs, selectedClubId);
  const showClubSelector = clubs.length > 0 && shouldShowClubSelector(pathname);
  const clubSelectValue = allowAllClubs
    ? selectedClubId && clubs.some((club) => club.id === selectedClubId)
      ? String(selectedClubId)
      : ALL_CLUBS_SELECT_VALUE
    : visibleClubId
      ? String(visibleClubId)
      : undefined;

  const activeId = useMemo(
    () => resolveActiveId(pathname, pinnedItem ? [...navItems, pinnedItem] : navItems),
    [pathname, navItems, pinnedItem],
  );

  useEffect(() => {
    if (allowAllClubs) {
      return;
    }
    if (visibleClubId && visibleClubId !== selectedClubId) {
      setSelectedClubId(visibleClubId);
    }
  }, [allowAllClubs, visibleClubId, selectedClubId, setSelectedClubId]);

  useEffect(() => {
    const sync = () => {
      setCollapsed(window.localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === "1");
      setCollapseReady(true);
      setHelpHintDismissed(window.localStorage.getItem(HELP_HINT_KEY) === "1");
      setGuideRun(parseGuideRun(window.sessionStorage.getItem(GUIDE_RUN_KEY)));
      setGuideReady(true);
    };
    sync();
  }, []);

  useEffect(() => {
    if (!helpOpen || HelpView) {
      return;
    }
    let cancelled = false;
    void import("@/components/help/help-panel").then((mod) => {
      if (!cancelled) {
        setHelpView(() => mod.HelpPanel);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [helpOpen, HelpView]);

  useEffect(() => {
    if (!guideRun || GuideView) {
      return;
    }
    let cancelled = false;
    void import("@/components/help/guide-layer").then((mod) => {
      if (!cancelled) {
        setGuideView(() => mod.GuideLayer);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [guideRun, GuideView]);

  const updateGuide = (next: GuideRun | null) => {
    if (!guideReady) {
      return;
    }
    if (next) {
      window.sessionStorage.setItem(GUIDE_RUN_KEY, JSON.stringify(next));
    } else {
      window.sessionStorage.removeItem(GUIDE_RUN_KEY);
    }
    setGuideRun(next);
  };

  const startGuide = (id: string) => {
    updateGuide({ id, stepId: "", mode: "walk" });
    setHelpOpen(false);
  };

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (guideRun) {
        return;
      }
      if (event.key !== "?" || event.metaKey || event.ctrlKey || event.altKey || event.repeat) {
        return;
      }
      const target = event.target instanceof HTMLElement ? event.target : null;
      const tag = target?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target?.isContentEditable) {
        return;
      }
      if (document.querySelector("[role='dialog'], [role='menu']")) {
        return;
      }
      event.preventDefault();
      setHelpOpen(true);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [guideRun]);

  useEffect(() => {
    if (!collapseReady) {
      return;
    }
    window.localStorage.setItem(SIDEBAR_COLLAPSED_KEY, collapsed ? "1" : "0");
  }, [collapseReady, collapsed]);

  useEffect(() => {
    if (!getToken()) {
      return;
    }
    let cancelled = false;
    const loadMe = async () => {
      try {
        const response = await apiRequest<AuthMeResponse>("/api/auth/me/");
        if (!cancelled) {
          setMe(response);
          const desks = response.desks ?? [];
          if (!readActiveDeskHeader()) {
            const chosen = defaultDesk(desks, response.last_desk ?? null, response.role, response.home_club_id ?? null);
            if (chosen) {
              rememberActiveDesk(deskHeaderValue(chosen));
              if (chosen.club_id) {
                persistSelectedClubId(chosen.club_id);
              }
            }
          }
          setActiveHeader(readActiveDeskHeader());
        }
      } catch {
        if (!cancelled) {
          setMe(null);
        }
      }
    };
    void loadMe();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const sync = () => {
      const raw = window.sessionStorage.getItem("ltf_recovery_remaining");
      if (raw == null) {
        return;
      }
      const count = Number(raw);
      if (Number.isInteger(count) && count >= 0) {
        setRecoveryLeft(count);
      }
    };
    sync();
  }, []);

  useEffect(() => {
    return () => {
      stopCelebration.current?.();
      if (enrolToastTimer.current) {
        window.clearTimeout(enrolToastTimer.current);
      }
    };
  }, []);

  const showEnrolmentSuccess = () => {
    setSecurityOpen(false);
    setEnrolToast(true);
    stopCelebration.current = playMfaCelebration();
    if (enrolToastTimer.current) {
      window.clearTimeout(enrolToastTimer.current);
    }
    enrolToastTimer.current = window.setTimeout(() => setEnrolToast(false), 4000);
  };

  const handleSignOut = async () => {
    await logout();
    clearToken();
    clearActiveDesk();
    persistSelectedClubId(null);
    setMe(null);
    router.push(`/${locale}/login`);
  };

  const desks = me?.desks ?? [];
  const storedHeader = activeHeader ?? readActiveDeskHeader();
  const shownHeader = displayedDeskHeader(pathname, storedHeader, desks);
  const activeDesk = desks.find((desk) => deskHeaderValue(desk) === shownHeader) ?? null;
  const deskReadOnly = activeDesk?.level === "read_only";
  const helpDesk = activeDesk?.desk ?? (me?.is_superuser ? "ops" : me?.role ?? null);

  useEffect(() => {
    rememberDeskLevel(activeDesk?.level ?? null);
  }, [activeDesk]);
  const needed = pathNeedsDesk(pathname);
  const neededGrant = grantForPath(desks, needed);
  const askToSwitch = shouldAskDeskSwitch({ pathname, header: storedHeader, desks });

  useEffect(() => {
    const sync = () => {
      if (suppressAsk.current) {
        suppressAsk.current = false;
        return;
      }
      setPendingDesk(askToSwitch ? neededGrant : null);
    };
    sync();
  }, [askToSwitch, neededGrant]);

  useEffect(() => {
    if (desks.length < 2 || !activeDesk?.club_id || activeDesk.club_id === selectedClubId) {
      return;
    }
    setSelectedClubId(activeDesk.club_id);
  }, [activeDesk, desks.length, selectedClubId, setSelectedClubId]);

  const deskNames: Record<string, string> = {
    ltf_admin: t("roleLtfAdmin"),
    disciplinary: t("roleDisciplinary"),
    ltf_finance: t("roleLtfFinance"),
    club_admin: t("roleClubAdmin"),
    coach: t("roleCoach"),
    member: t("roleMember"),
    ops: t("roleSuperuser"),
  };

  useEffect(() => {
    if (deskChosenHere.current || opsAligned.current || pathNeedsDesk(pathname) !== "ops") {
      return;
    }
    const desksNow = me?.desks ?? [];
    if (!grantForPath(desksNow, "ops")) {
      return;
    }
    const plan = planOpsDeskAlign({
      pathname,
      header: readActiveDeskHeader(),
      activeHeader,
      desks: desksNow,
      serverPending: opsServerSyncPending(),
    });
    opsAligned.current = true;
    if (plan.writeHeader) {
      rememberActiveDesk(plan.writeHeader, { silent: true });
    }
    if (!plan.sync) {
      return;
    }
    clearOpsServerSync();
    void selectDesk(plan.sync).catch((error) => {
      markOpsServerSyncPending();
      if (deskChosenHere.current) {
        return;
      }
      if (error instanceof AuthApiError && error.code === "desk_not_granted") {
        rememberActiveDesk(null);
        setActiveHeader(null);
        router.refresh();
        return;
      }
      const message = error instanceof Error ? error.message : "";
      const presented = presentAuthError(message);
      if (presented.code === "account_unavailable" || presented.code === "token_sunset") {
        return;
      }
      setSwitchNotice(presented.text);
    });
  }, [pathname, me, activeHeader, router]);

  const applySwitch = async (desk: DeskChoice) => {
    deskChosenHere.current = true;
    clearOpsServerSync();
    suppressAsk.current = true;
    setSwitchNotice(null);
    try {
      const saved = await selectDesk(desk);
      const header = deskHeaderValue(saved);
      if (saved.club_id) {
        persistSelectedClubId(saved.club_id);
        setSelectedClubId(saved.club_id);
      }
      rememberActiveDesk(header);
      setActiveHeader(header);
      const route = routeForDesk(saved.desk, locale);
      if (route && pathname !== route) {
        router.push(route);
      }
      setPendingDesk(null);
      const response = await apiRequest<AuthMeResponse>("/api/auth/me/");
      setMe(response);
    } catch (error) {
      suppressAsk.current = false;
      setSwitchNotice(error instanceof Error ? error.message : "");
    }
  };

  const requestSwitch = (desk: DeskChoice) => {
    if (activeDesk && switchNeedsConfirm(pathname, activeDesk.desk, locale)) {
      setPendingDesk(desk);
      return;
    }
    void applySwitch(desk);
  };

  const displayName = me?.first_name?.trim() || me?.username || t("welcomeFallbackName");
  const roleLabel = me
    ? me.is_superuser
      ? t("roleSuperuser")
      : ({
          ltf_admin: t("roleLtfAdmin"),
          ltf_finance: t("roleLtfFinance"),
          club_admin: t("roleClubAdmin"),
          coach: t("roleCoach"),
          member: t("roleMember"),
        }[me.role] ?? me.role)
    : "";

  const isOpsDashboard = (pathname || "").includes("/dashboard/ops");
  const federationHref = me
    ? getDashboardRouteForRole(me.role, locale)
    : null;
  const showOpsConsoleButton = Boolean(me?.is_superuser && !isOpsDashboard);
  const showFederationDashboardButton = showFederationDashboardLink({
    isSuperuser: Boolean(me?.is_superuser),
    onOpsDashboard: isOpsDashboard,
    role: me?.role ?? "",
    desks,
  });

  const renderSidebar = (iconOnly: boolean, showCollapse: boolean) => {
    const blocks: Array<{ key: string; group: AppNavGroup | null; items: AppNavItem[] }> = [];
    for (const item of navItems) {
      const groupId = item.group?.id ?? "";
      const last = blocks[blocks.length - 1];
      if (last && (last.group?.id ?? "") === groupId) {
        last.items.push(item);
      } else {
        blocks.push({ key: groupId || `plain-${item.id}`, group: item.group ?? null, items: [item] });
      }
    }

    return (
      <div className="flex h-full min-h-0 flex-col">
        <div className={cn("flex items-center gap-2 py-3", iconOnly ? "justify-center px-2" : "px-3")}>
          <Image
            src="/brand/ltf-logo-transparent.png"
            alt="LTF"
            width={113}
            height={34}
            className={iconOnly ? "brand-logo-compact" : "brand-logo-sidebar"}
          />
          {iconOnly ? null : (
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold leading-tight text-foreground">{t("appTitle")}</p>
            </div>
          )}
        </div>
        <nav aria-label={t("navigationLabel")} className={cn("sidebar-scroll flex min-h-0 flex-1 flex-col gap-1 pb-4", iconOnly ? "px-2" : "px-3")}>
          {blocks.map((block, index) => (
            <div key={block.key} className="flex flex-col gap-1">
              {index > 0 ? (
                <div className={cn("mx-2 border-t border-border", iconOnly ? "my-1" : "mt-3")} role="presentation" />
              ) : null}
              {block.group && !iconOnly ? (
                <SidebarLabelTip text={block.group.label}>
                  <p
                    data-nav-label
                    className={cn("sidebar-group-label px-3 pb-1 text-center text-sm italic uppercase tracking-wide text-muted", index === 0 ? "pt-1" : "pt-3")}
                  >
                    {block.group.label}
                  </p>
                </SidebarLabelTip>
              ) : null}
              {block.group && iconOnly ? <p className="sr-only">{block.group.label}</p> : null}
              {block.items.map((item) => {
                const Icon = item.icon;
                const isActive = item.id === activeId;
                const countLabel = item.badgeCount ? (item.badgeCount > 99 ? "99+" : String(item.badgeCount)) : "";
                const attentionLabel = [item.badgeNew, countLabel].filter(Boolean).join(" ");
                const accessibleName = attentionLabel ? `${item.label}, ${attentionLabel}` : undefined;
                return (
                  <SidebarLabelTip
                    key={item.id}
                    text={accessibleName ?? item.label}
                    force={iconOnly}
                    side={iconOnly ? "right" : "bottom"}
                  >
                  <Link
                    href={item.href}
                    aria-label={accessibleName}
                    aria-current={isActive ? "page" : undefined}
                    data-has-badge={item.badgeCount || item.badgeNew ? "true" : undefined}
                    onClick={() => setNavOpen(false)}
                    className={cn(
                      "sidebar-nav-link relative transition-colors",
                      iconOnly && "sidebar-nav-link-icon",
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "text-muted hover:bg-secondary hover:text-foreground"
                    )}
                  >
                    {item.badgeNew ? (
                      <span
                        className={cn(
                          "pointer-events-none absolute left-1/2 top-0.5 -translate-x-1/2 text-xs font-semibold leading-none",
                          isActive ? "text-primary-foreground" : "text-primary"
                        )}
                      >
                        {item.badgeNew}
                      </span>
                    ) : null}
                    {countLabel ? (
                      <span
                        className={cn(
                          "pointer-events-none absolute right-1 top-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-[var(--radius-chip)] px-1.5 text-xs font-semibold",
                          isActive ? "bg-surface text-primary" : "bg-primary text-primary-foreground"
                        )}
                      >
                        {countLabel}
                      </span>
                    ) : null}
                    <Icon className="sidebar-nav-icon size-4 shrink-0" aria-hidden />
                    <span data-nav-label className={cn("min-w-0 truncate", iconOnly && "sr-only")}>{item.label}</span>
                  </Link>
                  </SidebarLabelTip>
                );
              })}
            </div>
          ))}
        </nav>
        {pinnedItem ? (
          <div className={cn("mt-auto border-t border-border", iconOnly ? "px-2 py-2" : "px-3 py-2")}>
            {(() => {
              const item = pinnedItem;
              const Icon = item.icon;
              const isActive = item.id === activeId;
              return (
                <SidebarLabelTip text={item.label} force={iconOnly} side={iconOnly ? "right" : "bottom"}>
                  <Link
                    href={item.href}
                    aria-current={isActive ? "page" : undefined}
                    onClick={() => setNavOpen(false)}
                    className={cn(
                      "sidebar-nav-link relative transition-colors",
                      iconOnly && "sidebar-nav-link-icon",
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "text-muted hover:bg-secondary hover:text-foreground"
                    )}
                  >
                    <Icon className="sidebar-nav-icon size-4 shrink-0" aria-hidden />
                    <span data-nav-label className={cn("min-w-0 truncate", iconOnly && "sr-only")}>{item.label}</span>
                  </Link>
                </SidebarLabelTip>
              );
            })()}
          </div>
        ) : null}
        <div className={cn("flex border-t border-border", pinnedItem ? "" : "mt-auto", iconOnly ? "flex-col items-center gap-1 px-2 py-2" : "items-center gap-2 px-3 py-3")}>
          {showCollapse ? (
            <button
              type="button"
              className="inline-flex size-[var(--control-height)] shrink-0 items-center justify-center rounded-[var(--radius-control)] text-muted hover:bg-secondary hover:text-foreground"
              aria-pressed={iconOnly}
              aria-label={iconOnly ? t("sidebarExpand") : t("sidebarCollapse")}
              onClick={() => setCollapsed((current) => !current)}
            >
              {iconOnly ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
            </button>
          ) : null}
          <AppVersionLink className={iconOnly ? "sr-only" : "min-w-0"} />
        </div>
      </div>
    );
  };

  const isWorkspace = variant === "workspace";

  return (
    <DeskAccessContext.Provider value={{ readOnly: deskReadOnly, viewOnlyLabel: t("deskViewOnlyAction") }}>
    <div
      data-tone={tone === "brand" ? "brand" : undefined}
      className={cn("bg-background text-foreground", isWorkspace ? "flex h-screen overflow-hidden" : "min-h-screen lg:flex")}
    >
      {isWorkspace ? null : (
        <aside
          className={cn(
            "sticky top-0 hidden h-screen shrink-0 overflow-hidden border-r border-border bg-surface transition-[width] duration-200 lg:block",
            collapsed ? "w-[var(--sidebar-width-collapsed)]" : "w-[var(--sidebar-width)]"
          )}
        >
          {renderSidebar(collapsed, true)}
        </aside>
      )}

      {navOpen && !isWorkspace ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-[var(--modal-backdrop)]"
            aria-label={t("navClose")}
            onClick={() => setNavOpen(false)}
          />
          <aside className="relative h-full w-[min(var(--sidebar-width),86vw)] bg-surface shadow-[var(--shadow-float)]">
            <button
              type="button"
              className="absolute right-3 top-3 inline-flex size-[var(--control-height)] items-center justify-center rounded-[var(--radius-control)] text-muted hover:bg-secondary hover:text-foreground"
              onClick={() => setNavOpen(false)}
              aria-label={t("navClose")}
            >
              <X className="size-5" />
            </button>
            {renderSidebar(false, false)}
          </aside>
        </div>
      ) : null}

      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="z-40 shrink-0 border-b border-border/80 bg-surface/90 backdrop-blur-md">
          <div
            className={cn(
              "flex min-h-[var(--topbar-height)] min-w-0 flex-nowrap items-center gap-2",
              isWorkspace ? "px-3 py-1.5" : "px-[var(--page-padding-x)] py-1.5"
            )}
          >
            {isWorkspace ? null : (
              <Button
                type="button"
                variant="outline"
                size="icon"
                className="shrink-0 lg:hidden"
                onClick={() => setNavOpen(true)}
                aria-label={t("navOpen")}
              >
                <Menu className="size-4" />
              </Button>
            )}
            <div className="flex min-w-0 flex-1 items-center gap-2">
              <div className="min-w-0">
                {tone === "brand" || tone === "overview" ? (
                  <h1 className="sr-only">{title}</h1>
                ) : (
                  <div className="flex min-w-0 items-center gap-1.5">
                    <h1 className="min-w-0 truncate text-title text-foreground">{title}</h1>
                    {subtitle && hintSubtitle ? (
                      <InfoHint ariaLabel={t("aboutTitle", { title })}>{subtitle}</InfoHint>
                    ) : null}
                  </div>
                )}
                {subtitle && !hintSubtitle && !isWorkspace && tone !== "brand" && tone !== "overview" ? <p className="mt-0.5 truncate text-meta">{subtitle}</p> : null}
                {deskReadOnly ? (
                  <span className="mt-0.5 inline-flex" title={t("deskViewOnlyHint")}>
                    <StatusBadge label={t("deskViewOnly")} tone="info" />
                  </span>
                ) : null}
              </div>
            </div>

            <div className="flex min-w-0 flex-1 items-center justify-end gap-2">
              {showLegacyClubPicker(desks.length) && showClubSelector ? (
                <ClubSwitcher
                  clubs={clubs}
                  value={clubSelectValue}
                  onValueChange={(value) =>
                    setSelectedClubId(value === ALL_CLUBS_SELECT_VALUE ? null : Number(value))
                  }
                  allowAllClubs={allowAllClubs}
                  allClubsLabel={t("allClubsOption")}
                  placeholder={t("selectedClubPlaceholder")}
                  ariaLabel={t("selectedClubLabel")}
                  searchPlaceholder={t("clubSearchPlaceholder")}
                  emptyMessage={t("clubSearchEmpty")}
                />
              ) : null}

              {me?.demo_mode ? (
                <p className="rounded-[var(--radius-control)] border border-border bg-secondary px-2.5 py-1 text-meta text-foreground">
                  {t("demoBadge")}
                </p>
              ) : null}

              {desks.length > 1 ? (
                <div className="min-w-0 flex-1">
                  <DeskSwitcher
                    desks={desks}
                    active={activeDesk}
                    names={deskNames}
                    viewOnlyLabel={t("deskViewOnly")}
                    menuLabel={t("deskSwitcherLabel")}
                    onSelect={requestSwitch}
                  />
                </div>
              ) : null}

              <div className="flex shrink-0 items-center gap-2">
              {activeDesk?.desk === "member" || (!activeDesk && me?.role === "member") ? (
                <AdminNoticeBell audience="member" />
              ) : null}
              {!deskReadOnly && (activeDesk?.desk === "club_admin" || activeDesk?.desk === "ltf_admin" || (!activeDesk && (me?.role === "club_admin" || me?.role === "ltf_admin"))) ? (
                <AdminNoticeBell namespace={activeDesk?.desk === "ltf_admin" || (!activeDesk && me?.role === "ltf_admin") ? "LtfAdmin" : "ClubAdmin"} />
              ) : null}
              {!deskReadOnly && (activeDesk?.desk === "ltf_finance" || (!activeDesk && me?.role === "ltf_finance")) ? (
                <AdminNoticeBell audience="finance" />
              ) : null}
              {!deskReadOnly && activeDesk?.desk === "disciplinary" ? (
                <AdminNoticeBell namespace="LtfAdmin" />
              ) : null}
              <Button type="button" variant="outline" className="shrink-0" onClick={() => setHelpOpen(true)}>
                <CircleHelp aria-hidden />
                {t("help")}
              </Button>
              <HeaderMoreMenu
                name={displayName}
                role={roleLabel}
                onSecurity={() => setSecurityOpen(true)}
                onSignOut={() => void handleSignOut()}
                opsLabel={showOpsConsoleButton ? t("openOpsConsole") : undefined}
                onOps={
                  showOpsConsoleButton
                    ? () => {
                        activateOpsDesk(desks);
                        router.push(`/${locale}/dashboard/ops`);
                      }
                    : undefined
                }
                federationLabel={showFederationDashboardButton && federationHref ? t("openFederationDashboard") : undefined}
                onFederation={
                  showFederationDashboardButton && federationHref
                    ? () => router.push(federationHref)
                    : undefined
                }
              />
              </div>
            </div>
          </div>
        </header>

        {me && deskHasGuide(helpDesk) && !helpHintDismissed && !helpOpen && !guideRun ? (
          <div className="flex flex-wrap items-center gap-3 border-b border-border px-[var(--page-padding-x)] py-2">
            <p className="inline-flex items-center gap-2 text-sm text-foreground">
              <CircleHelp aria-hidden className="size-4 text-link" />
              {t("helpHint")}
            </p>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => {
                window.localStorage.setItem(HELP_HINT_KEY, "1");
                setHelpHintDismissed(true);
              }}
            >
              <X aria-hidden />
              {t("helpDismiss")}
            </Button>
          </div>
        ) : null}
        {recoveryLeft != null ? (
          <div className="flex flex-wrap items-center gap-3 border-b border-border px-[var(--page-padding-x)] py-2">
            <PageNotice tone={recoveryLeft <= 0 ? "danger" : recoveryLeft <= 3 ? "warning" : "info"}>
              {recoveryLeft <= 0 ? authCopy("mfaRecoveryUsedNone") : authCopy("mfaRecoveryUsed", { count: recoveryLeft })}
            </PageNotice>
            <Button
              type="button"
              variant="primary"
              onClick={() => setSecurityOpen(true)}
            >
              {authCopy("mfaMakeNewSet")}
            </Button>
          </div>
        ) : null}
        {me?.mfa?.grace && me.mfa.grace_until && !me.mfa.desk_block && !me.mfa.blocked ? (
          <div className="flex flex-wrap items-center gap-3 border-b border-border px-[var(--page-padding-x)] py-2">
            <PageNotice tone="info">{authCopy("mfaEnrolGrace", { days: daysUntil(me.mfa.grace_until) })}</PageNotice>
            <Button type="button" variant="primary" onClick={() => setSecurityOpen(true)}>
              {authCopy("mfaEnrolAction")}
            </Button>
          </div>
        ) : null}
        {helpOpen && HelpView ? (
          <HelpView
            locale={locale}
            desk={helpDesk}
            pathname={pathname ?? ""}
            onClose={() => setHelpOpen(false)}
            onStartGuide={startGuide}
          />
        ) : null}
        {guideRun && GuideView ? (
          <GuideView
            desk={helpDesk}
            pathname={pathname ?? ""}
            run={guideRun}
            onRunChange={updateGuide}
            onExit={() => updateGuide(null)}
            onOpenManual={() => setHelpOpen(true)}
          />
        ) : null}
        <MfaSecurityPanel
          open={securityOpen}
          status={me?.mfa ?? null}
          onClose={() => setSecurityOpen(false)}
          onEnrolled={showEnrolmentSuccess}
          onChanged={(next) => {
            setMe((current) => (current ? { ...current, mfa: next } : current));
            void apiRequest<AuthMeResponse>("/api/auth/me/")
              .then((fresh) => setMe(fresh))
              .catch(() => undefined);
          }}
        />
        <FloatingNotice
          open={enrolToast}
          token="mfa-enabled"
          tone="success"
          dismissLabel={authCopy("mfaClose")}
          onDismiss={() => setEnrolToast(false)}
        >
          <span data-guide="mfa.enabled">{authCopy("mfaEnabled")}</span>
        </FloatingNotice>
        <main
          className={cn(
            "min-w-0 flex-1",
            isWorkspace
              ? "flex min-h-0 flex-col overflow-hidden p-0"
              : "px-[var(--page-padding-x)] py-[var(--page-padding-y)]"
          )}
        >
          {pendingDesk ? (
            <DeskSwitchAsk
              title={t("deskSwitchTitle")}
              message={
                pendingDesk.desk === "ltf_admin"
                  ? t("deskSwitchAskAdmin")
                  : t("deskSwitchAsk", { desk: deskLabel(pendingDesk, deskNames) })
              }
              confirmLabel={t("deskSwitchConfirm")}
              stayLabel={t("deskSwitchStay")}
              onConfirm={() => void applySwitch(pendingDesk)}
              onStay={() => {
                const home = activeDesk ? routeForDesk(activeDesk.desk, locale) : getDashboardRouteForRole(me?.role ?? "", locale);
                setPendingDesk(null);
                if (home && pathname !== home) {
                  router.push(home);
                }
              }}
            />
          ) : me?.mfa?.blocked || me?.mfa?.desk_block ? (
            <div className="mx-auto max-w-xl space-y-3 py-8">
              <PageNotice tone="info">
                {me?.mfa?.desk_block === "mfa_required"
                  ? authCopy("mfaSessionNotice")
                  : me?.mfa?.desk_block === "mfa_recovery_required"
                    ? authCopy("mfaRecoveryNotice")
                    : me?.mfa?.grace && me?.mfa?.grace_until
                      ? authCopy("mfaEnrolGrace", { days: daysUntil(me?.mfa?.grace_until ?? "") })
                      : authCopy("mfaEnrolClosed")}
              </PageNotice>
              <Button type="button" variant="primary" onClick={() => setSecurityOpen(true)}>
                {authCopy("mfaEnrolAction")}
              </Button>
            </div>
          ) : isWorkspace ? (
            <div className="flex min-h-0 flex-1 flex-col">
              {switchNotice ? (
                <div className="p-3">
                  <SwitchRefusal message={switchNotice} setupLabel={authCopy("mfaEnrolAction")} onSetup={() => setSecurityOpen(true)} />
                </div>
              ) : null}
              <ViewOnlyScope>{children}</ViewOnlyScope>
            </div>
          ) : (
            <div className="w-full space-y-3">
              {switchNotice ? (
                <SwitchRefusal message={switchNotice} setupLabel={authCopy("mfaEnrolAction")} onSetup={() => setSecurityOpen(true)} />
              ) : null}
              <ViewOnlyScope>{children}</ViewOnlyScope>
            </div>
          )}
        </main>
      </div>
    </div>
    </DeskAccessContext.Provider>
  );
}
