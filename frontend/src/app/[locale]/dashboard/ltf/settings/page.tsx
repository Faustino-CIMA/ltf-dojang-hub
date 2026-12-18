"use client";

import { useCallback, useEffect, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { Landmark, Printer, Settings, SlidersHorizontal, UserCog } from "lucide-react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";

import {
  BrandingLogoUploadPayload,
  BrandingLogosManager,
} from "@/components/branding/branding-logos-manager";
import { LuAddressFields } from "@/components/clubmgmt/lu-address-fields";
import { LtfAdminLayout } from "@/components/ltf-admin/ltf-admin-layout";
import { EmptyState } from "@/components/club-admin/empty-state";
import { InfoHint } from "@/components/ui/info-hint";
import Link from "next/link";
import { LtfClubAdminsBoard } from "@/components/ltf-admin/ltf-club-admins-board";
import { LtfPrinterProfilesDesk } from "@/components/ltf-admin/ltf-printer-profiles-desk";
import { CommitteePage } from "@/components/clubmgmt/committee-page";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { UnderlineTabs } from "@/components/ui/underline-tabs";
import { Label } from "@/components/ui/label";
import { ActionNotices, FormPanel } from "@/components/ui/list-page-chrome";
import { joinStreetLine, splitStreetLine } from "@/lib/address-suggestion";
import { isValidRcsNumber, LBR_SEARCH_URL, normalizeRcsNumber } from "@/lib/rcs-number";
import {
  BrandingLogo,
  deleteFederationLogo,
  getFederationLogos,
  getFederationProfile,
  updateFederationLogo,
  updateFederationProfile,
  uploadFederationLogo,
} from "@/lib/ltf-admin-api";
import { CLUB_MANAGEMENT_MODULE_ID, getModuleStatus, isInstallEntitled } from "@/lib/modules-api";
import { FeatureSwitches } from "@/components/settings/feature-switches";
import {
  FEDERATION_FEATURE_DEFAULTS,
  mergeFederationFeatures,
  saveFederationFeatures,
  type FederationFeatures,
} from "@/lib/feature-flags";

const SETTINGS_TABS = ["profile", "printers", "committee", "club-admins", "features"] as const;
type SettingsTab = (typeof SETTINGS_TABS)[number];

function parseSettingsTab(value: string | null): SettingsTab {
  if (value && (SETTINGS_TABS as readonly string[]).includes(value)) {
    return value as SettingsTab;
  }
  return "profile";
}

function optionalEmail(value: string | undefined) {
  const text = (value ?? "").trim();
  if (!text) {
    return true;
  }
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text);
}

function optionalWebsite(value: string | undefined) {
  const text = (value ?? "").trim();
  if (!text) {
    return true;
  }
  const withScheme = text.includes("://") ? text : `https://${text}`;
  try {
    const url = new URL(withScheme);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

const federationSchema = z.object({
  name: z.string().min(1, "Federation name is required"),
  rcs_number: z
    .string()
    .optional()
    .refine((value) => isValidRcsNumber(value ?? ""), "invalid"),
  address_line1: z.string().optional(),
  address_line2: z.string().optional(),
  postal_code: z.string().optional(),
  locality: z.string().optional(),
  country: z.string().optional(),
  email: z.string().optional().refine(optionalEmail, "email"),
  website: z.string().optional().refine(optionalWebsite, "website"),
  club_tourist_transfer_threshold: z.coerce.number().int().min(1).max(99),
  license_photo_background_color: z
    .string()
    .regex(/^#[0-9A-Fa-f]{6}$/, "color"),
});

type FederationFormInput = z.input<typeof federationSchema>;
type FederationFormValues = z.output<typeof federationSchema>;

export default function LtfAdminSettingsPage() {
  const t = useTranslations("LtfAdmin");
  const common = useTranslations("Common");
  const router = useRouter();
  const pathname = usePathname();
  const locale = pathname?.split("/")[1] || "en";
  const searchParams = useSearchParams();
  const [activeTab, setActiveTabState] = useState<SettingsTab>(parseSettingsTab(searchParams.get("tab")));
  const [committeeOn, setCommitteeOn] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [logos, setLogos] = useState<BrandingLogo[]>([]);
  const [storedIban, setStoredIban] = useState("");
  const [isLoadingLogos, setIsLoadingLogos] = useState(false);
  const [logosLoadError, setLogosLoadError] = useState<string | null>(null);
  const [features, setFeatures] = useState<FederationFeatures>(FEDERATION_FEATURE_DEFAULTS);

  const {
    register,
    handleSubmit,
    reset,
    setValue,
    control,
    formState: { errors, isSubmitting },
  } = useForm<FederationFormInput, unknown, FederationFormValues>({
    resolver: zodResolver(federationSchema),
    defaultValues: {
      name: "",
      rcs_number: "",
      address_line1: "",
      address_line2: "",
      postal_code: "",
      locality: "",
      country: "",
      email: "",
      website: "",
      club_tourist_transfer_threshold: 3,
      license_photo_background_color: "#d9d9d9",
    },
  });
  const addressLine1 = useWatch({ control, name: "address_line1", defaultValue: "" }) ?? "";
  const addressLine2 = useWatch({ control, name: "address_line2", defaultValue: "" }) ?? "";
  const postalCode = useWatch({ control, name: "postal_code", defaultValue: "" }) ?? "";
  const localityValue = useWatch({ control, name: "locality", defaultValue: "" }) ?? "";
  const countryValue = useWatch({ control, name: "country", defaultValue: "" }) ?? "";

  const loadProfile = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const profile = await getFederationProfile();
      reset({
        name: profile.name,
        rcs_number: profile.rcs_number ?? "",
        address_line1: profile.address_line1 ?? "",
        address_line2: profile.address_line2 ?? "",
        postal_code: profile.postal_code ?? "",
        locality: profile.locality ?? "",
        country: profile.country ?? "",
        email: profile.email ?? "",
        website: profile.website ?? "",
        club_tourist_transfer_threshold: profile.club_tourist_transfer_threshold ?? 3,
        license_photo_background_color: (profile.license_photo_background_color || "#D9D9D9").toLowerCase(),
      });
      setStoredIban(profile.iban ?? "");
      setFeatures(mergeFederationFeatures(profile.features));
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("federationSettingsLoadError")
      );
    } finally {
      setIsLoading(false);
    }
  }, [reset, t]);

  const loadLogos = useCallback(async () => {
    setIsLoadingLogos(true);
    try {
      const response = await getFederationLogos();
      setLogos(response.logos);
      setLogosLoadError(null);
    } catch (error) {
      setLogosLoadError(error instanceof Error ? error.message : "Failed to load logos.");
    } finally {
      setIsLoadingLogos(false);
    }
  }, []);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  useEffect(() => {
    void loadLogos();
  }, [loadLogos]);

  useEffect(() => {
    let cancelled = false;
    getModuleStatus()
      .then((status) => {
        if (!cancelled) setCommitteeOn(isInstallEntitled(status, CLUB_MANAGEMENT_MODULE_ID));
      })
      .catch(() => {
        if (!cancelled) setCommitteeOn(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const setActiveTab = useCallback(
    (tab: SettingsTab) => {
      setActiveTabState(tab);
      const next = new URLSearchParams(searchParams.toString());
      if (tab === "profile") {
        next.delete("tab");
      } else {
        next.set("tab", tab);
      }
      const query = next.toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router, searchParams],
  );

  const onSubmit = async (values: FederationFormValues) => {
    setErrorMessage(null);
    setSuccessMessage(null);
    try {
      const saved = await updateFederationProfile({
        ...values,
        rcs_number: normalizeRcsNumber(values.rcs_number ?? ""),
      });
      reset({
        name: saved.name,
        rcs_number: saved.rcs_number ?? "",
        address_line1: saved.address_line1 ?? "",
        address_line2: saved.address_line2 ?? "",
        postal_code: saved.postal_code ?? "",
        locality: saved.locality ?? "",
        country: saved.country ?? "",
        email: saved.email ?? "",
        website: saved.website ?? "",
        club_tourist_transfer_threshold: saved.club_tourist_transfer_threshold ?? 3,
        license_photo_background_color: (saved.license_photo_background_color || "#D9D9D9").toLowerCase(),
      });
      setStoredIban(saved.iban ?? "");
      setSuccessMessage(t("federationSettingsSaved"));
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : t("federationSettingsSaveError")
      );
    }
  };

  const handleUploadLogo = async (payload: BrandingLogoUploadPayload) => {
    await uploadFederationLogo(payload);
    await loadLogos();
  };

  const handleSelectLogo = async (logoId: number) => {
    await updateFederationLogo(logoId, { is_selected: true });
    await loadLogos();
  };

  const handleDeleteLogo = async (logoId: number) => {
    await deleteFederationLogo(logoId);
    await loadLogos();
  };

  return (
    <LtfAdminLayout title={common("navSettingsHub")} subtitle={t("federationSettingsSubtitle")}>
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      {isLoading ? (
        <EmptyState title={t("loadingTitle")} description={t("loadingSubtitle")} loading />
      ) : (
        <div className="space-y-3">
          <UnderlineTabs
            idPrefix="ltf-settings"
            ariaLabel={t("ltfSettingsTabsAriaLabel")}
            value={activeTab === "committee" && !committeeOn ? "profile" : activeTab}
            onChange={setActiveTab}
            options={[
              { value: "profile", label: t("ltfSettingsProfileTab"), icon: Settings },
              { value: "printers", label: t("navPrinterProfiles"), icon: Printer },
              ...(committeeOn ? [{ value: "committee" as const, label: t("navCommittee"), icon: Landmark }] : []),
              { value: "club-admins", label: t("navClubAdmins"), icon: UserCog },
              { value: "features", label: t("ltfSettingsFeaturesTab"), icon: SlidersHorizontal },
            ]}
          />
          {activeTab === "features" ? (
            <div className="space-y-3">
              <FeatureSwitches
                title={t("ltfFeaturesFederationTitle")}
                rows={[
                  { id: "national_team", label: t("ltfFeatureNationalTeam"), checked: features.national_team },
                  {
                    id: "ltf_data_import",
                    label: t("ltfFeatureDataImport"),
                    hint: t("ltfFeatureDataImportHint"),
                    checked: features.ltf_data_import,
                  },
                ]}
                onToggle={(id, next) => {
                  const updated = { ...features, [id]: next };
                  setFeatures(updated);
                  void saveFederationFeatures(updated)
                    .then((saved) => {
                      setFeatures(saved);
                      setSuccessMessage(t("ltfFeaturesSaved"));
                    })
                    .catch((error: unknown) => {
                      setErrorMessage(error instanceof Error ? error.message : t("federationSettingsLoadError"));
                    });
                }}
              />
              <FeatureSwitches
                title={t("ltfFeaturesClubPermissionsTitle")}
                rows={[
                  {
                    id: "allow_clubs_print_license_cards",
                    label: t("ltfFeatureClubPrint"),
                    hint: t("ltfFeatureClubPrintHint"),
                    checked: features.allow_clubs_print_license_cards,
                  },
                ]}
                onToggle={(id, next) => {
                  const updated = { ...features, [id]: next };
                  setFeatures(updated);
                  void saveFederationFeatures(updated)
                    .then((saved) => {
                      setFeatures(saved);
                      setSuccessMessage(t("ltfFeaturesSaved"));
                    })
                    .catch((error: unknown) => {
                      setErrorMessage(error instanceof Error ? error.message : t("federationSettingsLoadError"));
                    });
                }}
              />
            </div>
          ) : null}
          {activeTab === "printers" ? <LtfPrinterProfilesDesk /> : null}
          {activeTab === "committee" && committeeOn ? <CommitteePage variant="ltf" embed /> : null}
          {activeTab === "club-admins" ? <LtfClubAdminsBoard /> : null}
          {activeTab === "profile" || (activeTab === "committee" && !committeeOn) ? (
          <>
          <FormPanel>
          <h2 className="text-section text-foreground">
            {t("federationSettingsFormTitle")}
          </h2>
          <p className="mt-2 text-sm text-muted">
            {t("federationSettingsFormSubtitle")}
          </p>

          <form className="mt-6" noValidate onSubmit={handleSubmit(onSubmit)}>
            <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="federation-name" required>{t("federationNameLabel")}</Label>
              <Input id="federation-name" placeholder={t("federationNamePlaceholder")} {...register("name")} />
              {errors.name ? <p className="text-sm text-destructive">{t("federationNameRequired")}</p> : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="federation-rcs">{t("rcsNumberLabel")}</Label>
              <Input id="federation-rcs" placeholder={t("rcsNumberPlaceholder")} {...register("rcs_number")} />
              <a
                href={LBR_SEARCH_URL}
                target="_blank"
                rel="noreferrer"
                className="text-sm text-primary underline-offset-2 hover:underline"
              >
                {t("openLbrSearch")}
              </a>
              {errors.rcs_number ? <p className="text-sm text-destructive">{t("rcsNumberInvalid")}</p> : null}
            </div>

            <div className="space-y-2 md:col-span-2">
              <h3 className="text-sm font-medium text-foreground">{t("headOfficeLabel")}</h3>
              <p className="text-xs text-muted">{t("federationOfficeHint")}</p>
              <LuAddressFields
                idPrefix="federation"
                allowBlankCountry
                value={{
                  ...splitStreetLine(addressLine1, { postal_code: postalCode, locality: localityValue }),
                  line2: addressLine2,
                  postal_code: postalCode,
                  locality: localityValue,
                  country: countryValue,
                  use_for_invoice: false,
                }}
                onChange={(next) => {
                  setValue("address_line1", joinStreetLine(next.house_number, next.street), { shouldDirty: true });
                  setValue("address_line2", next.line2, { shouldDirty: true });
                  setValue("postal_code", next.postal_code, { shouldDirty: true });
                  setValue("locality", next.locality, { shouldDirty: true });
                  setValue("country", next.country, { shouldDirty: true });
                }}
              />
            </div>

            <div className="space-y-2 md:col-span-2">
              <div className="flex items-center gap-2">
                <Label htmlFor="federation-email">{t("federationEmailLabel")}</Label>
                <InfoHint
                  size="compact"
                  ariaLabel={common("aboutTitle", { title: t("federationEmailLabel") })}
                >
                  {t("federationEmailHint")}
                </InfoHint>
              </div>
              <Input
                id="federation-email"
                type="email"
                placeholder={t("federationEmailPlaceholder")}
                aria-invalid={errors.email ? true : undefined}
                {...register("email")}
              />
              {errors.email ? <p className="text-sm text-destructive">{t("federationEmailInvalid")}</p> : null}
            </div>

            <div className="space-y-2 md:col-span-2">
              <div className="flex items-center gap-2">
                <Label htmlFor="federation-website">{t("federationWebsiteLabel")}</Label>
                <InfoHint
                  size="compact"
                  ariaLabel={common("aboutTitle", { title: t("federationWebsiteLabel") })}
                >
                  {t("federationWebsiteHint")}
                </InfoHint>
              </div>
              <Input
                id="federation-website"
                type="text"
                inputMode="url"
                placeholder={t("federationWebsitePlaceholder")}
                aria-invalid={errors.website ? true : undefined}
                {...register("website")}
              />
              {errors.website ? <p className="text-sm text-destructive">{t("federationWebsiteInvalid")}</p> : null}
            </div>

            <div className="space-y-2 md:col-span-2">
              <p className="text-sm text-foreground">{storedIban ? `IBAN ${storedIban}` : t("federationPaymentsEmpty")}</p>
              <Button variant="outline" asChild>
                <Link href={`/${locale}/dashboard/ltf-finance/settings?tab=payments`}>{t("federationPaymentsLink")}</Link>
              </Button>
            </div>

            <div className="space-y-2">
              <Label htmlFor="federation-photo-background" required>
                {t("licensePhotoBackgroundLabel")}
              </Label>
              <Input
                id="federation-photo-background"
                type="color"
                aria-invalid={errors.license_photo_background_color ? true : undefined}
                {...register("license_photo_background_color")}
              />
              <p className="text-xs text-muted">{t("licensePhotoBackgroundHint")}</p>
              {errors.license_photo_background_color ? (
                <p className="text-sm text-destructive">{t("licensePhotoBackgroundInvalid")}</p>
              ) : null}
            </div>

            <div className="space-y-2 md:col-span-2">
              <Label required>
                {t("clubTouristThresholdLabel")}
              </Label>
              <Input
                type="number"
                min={1}
                max={99}
                {...register("club_tourist_transfer_threshold")}
              />
              <p className="text-xs text-muted">{t("clubTouristThresholdHint")}</p>
              {errors.club_tourist_transfer_threshold ? (
                <p className="text-sm text-destructive">
                  {errors.club_tourist_transfer_threshold.message}
                </p>
              ) : null}
            </div>

            <div className="flex items-center gap-3">
              <Button type="submit" disabled={isSubmitting}>
                {t("saveFederationSettings")}
              </Button>
            </div>
            </div>
          </form>

          </FormPanel>

          <BrandingLogosManager
            logos={logos}
            isLoading={isLoadingLogos}
            loadError={logosLoadError}
            onUpload={handleUploadLogo}
            onSelect={handleSelectLogo}
            onDelete={handleDeleteLogo}
          />
          </>
          ) : null}
        </div>
      )}
    </LtfAdminLayout>
  );
}
