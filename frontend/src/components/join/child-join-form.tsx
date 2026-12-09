"use client";

import { ArrowLeft, ArrowRight, Send } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { LuAddressFields, type AddressValue } from "@/components/clubmgmt/lu-address-fields";
import { ImportSuccessConfetti } from "@/components/import/import-success-confetti";
import { WizardFooter, WizardStepPills } from "@/components/import/wizard-chrome";
import { JoinFileField } from "@/components/join/join-file-field";
import { SignatureHandoffDesk, useSignatureQrScreen } from "@/components/join/signature-handoff-desk";
import { SignaturePad } from "@/components/join/signature-pad";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cancelSignatureHandoff, lookupJoinAddress, submitChildJoin, type JoinHealthQuestion } from "@/lib/clubmgmt-api";
import { formatDisplayDate } from "@/lib/date-display";
import { nationalityOptions } from "@/lib/nationalities";
import { joinSsnError, ssnInputMode } from "@/lib/ssn-check";
import { dobCode, nameCode, phoneCode, postalProblem } from "@/lib/person-data";

const CHILD_ERRORS = [
  "age_child",
  "age_adult",
  "dob_invalid",
  "sex_invalid",
  "ssn_country",
  "ssn_invalid",
  "health_card",
  "birth_mismatch",
  "ssn_taken",
  "ssn_unaccepted",
  "name_required",
  "name_invalid",
  "name_looks_like_email",
  "phone_invalid",
  "postal_code_invalid",
  "nationality_invalid",
  "address_required",
  "contact_invalid",
  "rules_required",
  "signature_missing",
  "signer_mismatch",
  "signer_required",
  "health_consent",
  "health_unknown",
  "health_conflict",
  "summary_required",
  "summary_refused",
  "child_required",
  "child_invalid",
  "medico_required",
  "medico_invalid",
  "file_too_large",
  "fernet_missing",
  "email_unverified",
  "rate_submit",
  "form_failed",
] as const;

const CHANNELS = [
  ["publish_social", "publishSocial"],
  ["publish_webpage", "publishWebpage"],
  ["publish_print", "publishPrint"],
] as const;

const CHILD_RELATIONS = [
  "mother",
  "father",
  "grandparent",
  "aunt_uncle",
  "sibling",
  "family_friend",
  "other",
] as const;

type Requirement = "hidden" | "optional" | "required";
type Step = "guardian" | "children" | "address" | "rules" | "review" | "done";
type Publication = Record<string, boolean>;
type Contact = { lastName: string; firstName: string; relation: string; phone: string };
type Child = {
  lastName: string;
  firstName: string;
  birthDate: string;
  sex: string;
  nationality: string;
  ssnCountry: string;
  ssn: string;
  healthNone: boolean;
  healthCodes: string[];
  summary: string;
  healthConsent: boolean;
  publication: Publication;
  medico: File | null;
};

const STEPS: Step[] = ["guardian", "children", "address", "rules", "review"];

const emptyAddress: AddressValue = {
  postal_code: "",
  locality: "",
  street: "",
  house_number: "",
  line2: "",
  country: "LU",
  use_for_invoice: true,
};

const fieldClass =
  "h-[var(--control-height)] w-full rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 text-sm text-[var(--field-foreground)]";

function emptyChild(): Child {
  return {
    lastName: "",
    firstName: "",
    birthDate: "",
    sex: "",
    nationality: "",
    ssnCountry: "LU",
    ssn: "",
    healthNone: false,
    healthCodes: [],
    summary: "",
    healthConsent: false,
    publication: {},
    medico: null,
  };
}

function questionLabel(question: JoinHealthQuestion, locale: string) {
  if (locale === "fr") return question.label_fr;
  if (locale === "de") return question.label_de;
  if (locale === "lb") return question.label_lb;
  return question.label_en;
}

function yearsOld(iso: string) {
  const [year, month, day] = iso.split("-").map(Number);
  if (!year || !month || !day) return -1;
  const today = new Date();
  let years = today.getFullYear() - year;
  if (today.getMonth() + 1 < month || (today.getMonth() + 1 === month && today.getDate() < day)) years -= 1;
  return years;
}

export function ChildJoinForm({
  token,
  proof,
  email,
  clubName,
  medicoRequirement,
  healthQuestions = [],
  onLeave,
}: {
  token: string;
  proof: string;
  email: string;
  clubName: string;
  medicoRequirement: Requirement;
  healthQuestions?: JoinHealthQuestion[];
  onLeave: () => void;
}) {
  const t = useTranslations("Join");
  const common = useTranslations("Common");
  const locale = useLocale();
  const [step, setStep] = useState<Step>("guardian");
  const [guardianLast, setGuardianLast] = useState("");
  const [guardianFirst, setGuardianFirst] = useState("");
  const [guardianMobile, setGuardianMobile] = useState("");
  const [relation, setRelation] = useState("");
  const [alsoJoining, setAlsoJoining] = useState(false);
  const [guardianBirth, setGuardianBirth] = useState("");
  const [guardianSex, setGuardianSex] = useState("");
  const [guardianNationality, setGuardianNationality] = useState("");
  const [guardianSsnCountry, setGuardianSsnCountry] = useState("LU");
  const [guardianSsn, setGuardianSsn] = useState("");
  const [guardianHealthNone, setGuardianHealthNone] = useState(false);
  const [guardianHealthCodes, setGuardianHealthCodes] = useState<string[]>([]);
  const [guardianSummary, setGuardianSummary] = useState("");
  const [guardianConsent, setGuardianConsent] = useState(false);
  const [guardianPublication, setGuardianPublication] = useState<Publication>({});
  const [guardianMedico, setGuardianMedico] = useState<File | null>(null);
  const [children, setChildren] = useState<Child[]>([emptyChild()]);
  const [address, setAddress] = useState<AddressValue>(emptyAddress);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [signerName, setSignerName] = useState("");
  const [signature, setSignature] = useState<Blob | null>(null);
  const [signatureFrom, setSignatureFrom] = useState<"" | "pad" | "phone">("");
  const [phonePreview, setPhonePreview] = useState("");
  const signatureFromRef = useRef<"" | "pad" | "phone">("");
  const qrScreen = useSignatureQrScreen();
  const handoffTokenRef = useRef("");
  const [padKey, setPadKey] = useState(0);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const countries = nationalityOptions(locale);
  const lookupAddress = useCallback((postal: string, street = "") => lookupJoinAddress(token, postal, street), [token]);
  const stepIndex = STEPS.indexOf(step === "done" ? "review" : step);

  useEffect(() => {
    return () => {
      const current = handoffTokenRef.current;
      handoffTokenRef.current = "";
      if (!current) return;
      void cancelSignatureHandoff(token, current, proof).catch(() => undefined);
    };
  }, [proof, token]);

  function explain(error: unknown) {
    const detail = error instanceof Error ? error.message : "";
    if ((CHILD_ERRORS as readonly string[]).includes(detail)) {
      return t(detail as (typeof CHILD_ERRORS)[number]);
    }
    return t("form_failed");
  }

  function personError(birthDate: string, sex: string, nationality: string, ssnCountry: string, ssn: string, adult: boolean) {
    if (!birthDate || dobCode(birthDate)) return t("dob_invalid");
    const age = yearsOld(birthDate);
    if (adult && age < 18) return t("age_child");
    if (!adult && age >= 18) return t("age_adult");
    if (sex !== "M" && sex !== "F") return t("sex_invalid");
    if (!nationality) return t("nationality_invalid");
    const numberError = joinSsnError(ssnCountry, ssn, birthDate);
    if (numberError) return t(numberError);
    return "";
  }

  function healthError(healthNone: boolean, healthCodes: string[], summary: string, consent: boolean) {
    if (healthCodes.includes("other") && !summary.trim()) return t("summary_required");
    if ((healthNone || healthCodes.length > 0 || summary.trim()) && !consent) return t("health_consent");
    return "";
  }

  function guardianError() {
    if (!guardianLast.trim() || !guardianFirst.trim() || !guardianMobile.trim() || !relation) return t("name_required");
    if (nameCode(guardianLast) || nameCode(guardianFirst)) return t((nameCode(guardianLast) || nameCode(guardianFirst)) as "name_invalid");
    if (phoneCode(guardianMobile)) return t("phone_invalid");
    if (!alsoJoining) return "";
    return (
      personError(guardianBirth, guardianSex, guardianNationality, guardianSsnCountry, guardianSsn, true) ||
      healthError(guardianHealthNone, guardianHealthCodes, guardianSummary, guardianConsent)
    );
  }

  function childrenError() {
    if (children.length < 1) return t("child_required");
    const seen = new Set<string>();
    if (alsoJoining && guardianSsn.trim()) seen.add(`${guardianSsnCountry}:${guardianSsn.replace(/[\s.-]/g, "").toUpperCase()}`);
    for (const child of children) {
      if (!child.lastName.trim() || !child.firstName.trim()) return t("name_required");
      if (nameCode(child.lastName) || nameCode(child.firstName)) return t((nameCode(child.lastName) || nameCode(child.firstName)) as "name_invalid");
      const problem = personError(child.birthDate, child.sex, child.nationality, child.ssnCountry, child.ssn, false);
      if (problem) return problem;
      const health = healthError(child.healthNone, child.healthCodes, child.summary, child.healthConsent);
      if (health) return health;
      const key = `${child.ssnCountry}:${child.ssn.replace(/[\s.-]/g, "").toUpperCase()}`;
      if (seen.has(key)) return t("ssn_unaccepted");
      seen.add(key);
    }
    return "";
  }

  function addressError() {
    if (!address.postal_code || !address.locality || !address.street || !address.house_number) return t("address_required");
    if (postalProblem(address.postal_code, address.country || "LU")) return t("postal_code_invalid");
    for (const contact of contacts) {
      const started = contact.lastName || contact.firstName || contact.relation || contact.phone;
      if (started && (!contact.lastName.trim() || !contact.firstName.trim() || !contact.relation || !contact.phone.trim())) {
        return t("contact_invalid");
      }
      if (started && (nameCode(contact.lastName) || nameCode(contact.firstName) || phoneCode(contact.phone))) {
        return t(nameCode(contact.lastName) || nameCode(contact.firstName) || "phone_invalid");
      }
    }
    return "";
  }

  function rulesError() {
    if (medicoRequirement === "required" && alsoJoining && !guardianMedico) return t("medico_required");
    if (medicoRequirement === "required" && children.some((child) => !child.medico)) return t("medico_required");
    if (!signerName.trim()) return t("signer_required");
    if (!signature) return t("signature_missing");
    return "";
  }

  function stepError(which: Step) {
    if (which === "guardian") return guardianError();
    if (which === "children") return childrenError();
    if (which === "address") return addressError();
    if (which === "rules") return rulesError();
    return "";
  }

  function goNext() {
    const problem = stepError(step);
    if (problem) {
      setNotice(problem);
      return;
    }
    setNotice("");
    const next = STEPS[stepIndex + 1];
    if (next) setStep(next);
  }

  function goBack() {
    setNotice("");
    if (stepIndex <= 0) {
      onLeave();
      return;
    }
    const previous = STEPS[stepIndex - 1];
    if (previous) setStep(previous);
  }

  function patchChild(index: number, patch: Partial<Child>) {
    setChildren((current) => current.map((child, childIndex) => (childIndex === index ? { ...child, ...patch } : child)));
  }

  function sendApplication() {
    const problem = rulesError() || addressError() || childrenError() || guardianError();
    if (problem) {
      setNotice(problem);
      return;
    }
    const body = new FormData();
    body.set("proof", proof);
    body.set("guardian_last_name", guardianLast);
    body.set("guardian_first_name", guardianFirst);
    body.set("guardian_mobile", guardianMobile);
    body.set("guardian_relation", relation);
    body.set("also_joining", alsoJoining ? "true" : "false");
    if (alsoJoining) {
      body.set("guardian_date_of_birth", guardianBirth);
      body.set("guardian_sex", guardianSex);
      body.set("guardian_nationality", guardianNationality);
      body.set("guardian_ssn_country", guardianSsnCountry);
      body.set("guardian_social_security_number", guardianSsn);
      body.set("guardian_health_none", guardianHealthNone ? "true" : "false");
      body.set("guardian_health_codes", JSON.stringify(guardianHealthCodes));
      body.set("guardian_medical_summary", guardianHealthCodes.includes("other") ? guardianSummary : "");
      body.set("guardian_health_consent", guardianConsent ? "true" : "false");
      body.set(
        "guardian_publication",
        JSON.stringify({
          publish_social: Boolean(guardianPublication.publish_social),
          publish_webpage: Boolean(guardianPublication.publish_webpage),
          publish_print: Boolean(guardianPublication.publish_print),
        }),
      );
      if (guardianMedico) body.set("guardian_medico", guardianMedico);
    }
    body.set(
      "children",
      JSON.stringify(
        children.map((child) => ({
          last_name: child.lastName,
          first_name: child.firstName,
          date_of_birth: child.birthDate,
          sex: child.sex,
          nationality: child.nationality,
          ssn_country: child.ssnCountry,
          social_security_number: child.ssn,
          health_none: child.healthNone,
          health_codes: child.healthCodes,
          medical_summary: child.healthCodes.includes("other") ? child.summary : "",
          health_consent: child.healthConsent,
          publication: {
            publish_social: Boolean(child.publication.publish_social),
            publish_webpage: Boolean(child.publication.publish_webpage),
            publish_print: Boolean(child.publication.publish_print),
          },
        })),
      ),
    );
    children.forEach((child, index) => {
      if (child.medico) body.set(`medico_${index}`, child.medico);
    });
    body.set("address", JSON.stringify(address));
    body.set(
      "emergency",
      JSON.stringify(
        contacts
          .filter((contact) => contact.lastName || contact.firstName || contact.relation || contact.phone)
          .map((contact) => ({
            last_name: contact.lastName,
            first_name: contact.firstName,
            relation: contact.relation,
            phone: contact.phone,
          })),
      ),
    );
    body.set("signer_name", signerName);
    if (signature) body.set("signature", signature, "signature.png");
    setBusy(true);
    setNotice("");
    void submitChildJoin(token, body)
      .then(() => setStep("done"))
      .catch((error: unknown) => setNotice(explain(error)))
      .finally(() => setBusy(false));
  }

  if (step === "done") {
    return (
      <section className="space-y-4">
        <ImportSuccessConfetti active />
        <div className="wizard-step-in space-y-3 rounded-[var(--radius-card)] border border-border bg-card p-4">
          <h2 className="text-lg font-semibold text-foreground">{t("wizardWelcome", { club: clubName })}</h2>
          <p className="text-sm text-foreground">{t("wizardWelcomeBody")}</p>
        </div>
      </section>
    );
  }

  return (
    <section className="min-w-0 space-y-3">
      <WizardStepPills
        steps={[
          { id: "guardian", label: t("wizardGuardian") },
          { id: "children", label: t("wizardChildren") },
          { id: "address", label: t("wizardAddress") },
          { id: "rules", label: t("wizardRules") },
          { id: "review", label: t("wizardReview") },
        ]}
        currentId={step}
      />
      <div key={step} className="wizard-step-in min-w-0 space-y-4 overflow-x-hidden rounded-[var(--radius-card)] border border-border bg-card p-3">
        {step === "guardian" ? (
          <div className="grid gap-4 md:grid-cols-2">
            <h2 className="text-lg font-semibold text-foreground md:col-span-2">{t("guardianTitle")}</h2>
            <div className="space-y-2">
              <Label htmlFor="guardian-last-name">{t("lastName")}</Label>
              <Input id="guardian-last-name" autoComplete="family-name" value={guardianLast} onChange={(event) => setGuardianLast(event.target.value)} />
              {guardianLast.trim() && nameCode(guardianLast) ? <p className="text-sm text-destructive">{t(nameCode(guardianLast) as "name_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="guardian-first-name">{t("firstName")}</Label>
              <Input id="guardian-first-name" autoComplete="given-name" value={guardianFirst} onChange={(event) => setGuardianFirst(event.target.value)} />
              {guardianFirst.trim() && nameCode(guardianFirst) ? <p className="text-sm text-destructive">{t(nameCode(guardianFirst) as "name_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="guardian-email">{t("emailLabel")}</Label>
              <p id="guardian-email" className="text-sm font-medium text-foreground">{email}</p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="guardian-mobile">{t("guardianMobile")}</Label>
              <Input id="guardian-mobile" type="tel" value={guardianMobile} onChange={(event) => setGuardianMobile(event.target.value)} />
              {guardianMobile.trim() && phoneCode(guardianMobile) ? <p className="text-sm text-destructive">{t("phone_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="guardian-relation">{t("childRelation")}</Label>
              <select id="guardian-relation" className={fieldClass} value={relation} onChange={(event) => setRelation(event.target.value)}>
                <option value="">{t("relationChoose")}</option>
                {CHILD_RELATIONS.map((item) => (
                  <option key={item} value={item}>{t(`childRelation_${item}`)}</option>
                ))}
              </select>
            </div>
            <label className="flex items-start gap-2 text-sm text-foreground md:col-span-2">
              <input type="checkbox" className="mt-1" checked={alsoJoining} onChange={(event) => setAlsoJoining(event.target.checked)} />
              <span>{t("alsoJoining")}</span>
            </label>
            {alsoJoining ? (
              <PersonFields
                idPrefix="guardian"
                countries={countries}
                birthDate={guardianBirth}
                sex={guardianSex}
                nationality={guardianNationality}
                ssnCountry={guardianSsnCountry}
                ssn={guardianSsn}
                onBirthDate={setGuardianBirth}
                onSex={setGuardianSex}
                onNationality={setGuardianNationality}
                onSsnCountry={setGuardianSsnCountry}
                onSsn={setGuardianSsn}
              />
            ) : null}
          </div>
        ) : null}
        {step === "guardian" && alsoJoining ? (
          <HealthAndConsent
            idPrefix="guardian"
            locale={locale}
            questions={healthQuestions}
            healthNone={guardianHealthNone}
            healthCodes={guardianHealthCodes}
            summary={guardianSummary}
            consent={guardianConsent}
            publication={guardianPublication}
            medico={guardianMedico}
            medicoRequirement={medicoRequirement}
            onHealthNone={setGuardianHealthNone}
            onHealthCodes={setGuardianHealthCodes}
            onSummary={setGuardianSummary}
            onConsent={setGuardianConsent}
            onPublication={setGuardianPublication}
            onMedico={setGuardianMedico}
          />
        ) : null}
        {step === "children"
          ? children.map((child, index) => (
              <div key={index} className="space-y-4 rounded-[var(--radius-card)] border border-border p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-lg font-semibold text-foreground">{t("childHeading", { count: index + 1 })}</h2>
                  {children.length > 1 ? (
                    <Button type="button" variant="outline" onClick={() => setChildren((current) => current.filter((_, childIndex) => childIndex !== index))}>
                      {t("removeChild")}
                    </Button>
                  ) : null}
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor={`child-${index}-last-name`}>{t("lastName")}</Label>
                    <Input id={`child-${index}-last-name`} value={child.lastName} onChange={(event) => patchChild(index, { lastName: event.target.value })} />
                    {child.lastName.trim() && nameCode(child.lastName) ? <p className="text-sm text-destructive">{t(nameCode(child.lastName) as "name_invalid")}</p> : null}
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor={`child-${index}-first-name`}>{t("firstName")}</Label>
                    <Input id={`child-${index}-first-name`} value={child.firstName} onChange={(event) => patchChild(index, { firstName: event.target.value })} />
                    {child.firstName.trim() && nameCode(child.firstName) ? <p className="text-sm text-destructive">{t(nameCode(child.firstName) as "name_invalid")}</p> : null}
                  </div>
                  <PersonFields
                    idPrefix={`child-${index}`}
                    countries={countries}
                    birthDate={child.birthDate}
                    sex={child.sex}
                    nationality={child.nationality}
                    ssnCountry={child.ssnCountry}
                    ssn={child.ssn}
                    onBirthDate={(value) => patchChild(index, { birthDate: value })}
                    onSex={(value) => patchChild(index, { sex: value })}
                    onNationality={(value) => patchChild(index, { nationality: value })}
                    onSsnCountry={(value) => patchChild(index, { ssnCountry: value })}
                    onSsn={(value) => patchChild(index, { ssn: value })}
                  />
                </div>
                <HealthAndConsent
                  idPrefix={`child-${index}`}
                  locale={locale}
                  questions={healthQuestions}
                  healthNone={child.healthNone}
                  healthCodes={child.healthCodes}
                  summary={child.summary}
                  consent={child.healthConsent}
                  publication={child.publication}
                  medico={child.medico}
                  medicoRequirement={medicoRequirement}
                  onHealthNone={(value) => patchChild(index, { healthNone: value, healthCodes: value ? [] : child.healthCodes, summary: value ? "" : child.summary })}
                  onHealthCodes={(value) => patchChild(index, { healthCodes: value, healthNone: false, summary: value.includes("other") ? child.summary : "" })}
                  onSummary={(value) => patchChild(index, { summary: value })}
                  onConsent={(value) => patchChild(index, { healthConsent: value })}
                  onPublication={(value) => patchChild(index, { publication: value })}
                  onMedico={(value) => patchChild(index, { medico: value })}
                />
              </div>
            ))
          : null}
        {step === "children" ? (
          <Button type="button" variant="outline" onClick={() => setChildren((current) => [...current, emptyChild()])}>
            {t("addChild")}
          </Button>
        ) : null}
        {step === "address" ? (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-foreground">{t("wizardAddress")}</h2>
            <LuAddressFields
              idPrefix="child-address"
              value={address}
              onChange={setAddress}
              lookupAddress={lookupAddress}
              postalError={postalProblem(address.postal_code, address.country || "LU") ? t("postal_code_invalid") : ""}
            />
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-foreground">{t("emergencyTitle")}</h3>
              <p className="text-sm text-muted">{t("emergencyOther")}</p>
              <p className="text-sm text-muted">{t("childRelationHint")}</p>
              {contacts.map((contact, index) => (
                <div key={index} className="space-y-2 rounded-[var(--radius-card)] border border-border p-3">
                  <Label htmlFor={`child-contact-last-${index}`}>{t("contactLast")}</Label>
                  <Input id={`child-contact-last-${index}`} value={contact.lastName} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, lastName: event.target.value } : row)))} />
                  <Label htmlFor={`child-contact-first-${index}`}>{t("contactFirst")}</Label>
                  <Input id={`child-contact-first-${index}`} value={contact.firstName} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, firstName: event.target.value } : row)))} />
                  <Label htmlFor={`child-contact-relation-${index}`}>{t("childRelation")}</Label>
                  <select id={`child-contact-relation-${index}`} className={fieldClass} value={contact.relation} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, relation: event.target.value } : row)))}>
                    <option value="">{t("relationChoose")}</option>
                    {CHILD_RELATIONS.map((item) => (
                      <option key={item} value={item}>{t(`childRelation_${item}`)}</option>
                    ))}
                  </select>
                  <Label htmlFor={`child-contact-phone-${index}`}>{t("contactPhone")}</Label>
                  <Input id={`child-contact-phone-${index}`} type="tel" value={contact.phone} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, phone: event.target.value } : row)))} />
                </div>
              ))}
              {contacts.length < 3 ? (
                <Button type="button" variant="outline" onClick={() => setContacts((current) => [...current, { lastName: "", firstName: "", relation: "", phone: "" }])}>
                  {t("addContact")}
                </Button>
              ) : null}
            </div>
          </div>
        ) : null}
        {step === "review" ? (
          <div className="space-y-3 text-sm text-foreground">
            <h2 className="text-lg font-semibold">{t("wizardReview")}</h2>
            <p>
              <span className="text-muted">{t("guardianTitle")}: </span>
              {guardianLast} {guardianFirst}
              {relation ? `, ${t(`childRelation_${relation}`)}` : ""}
            </p>
            {contacts
              .filter((contact) => contact.lastName || contact.firstName || contact.relation)
              .map((contact, index) => (
                <p key={index}>
                  <span className="text-muted">{t("emergencyTitle")}: </span>
                  {contact.lastName} {contact.firstName}
                  {contact.relation ? `, ${t(`childRelation_${contact.relation}`)}` : ""}
                </p>
              ))}
            {children.map((child, index) => (
              <p key={index}>
                <span className="text-muted">{t("childHeading", { count: index + 1 })}: </span>
                {child.lastName} {child.firstName}
                {child.birthDate ? `, ${formatDisplayDate(child.birthDate)}` : ""}
                {child.ssn.trim() ? ", •••••••••••••" : ""}
              </p>
            ))}
          </div>
        ) : null}
        {notice ? <p className="text-sm text-destructive">{notice}</p> : null}
      </div>
      <div className={step === "rules" ? "space-y-4 rounded-[var(--radius-card)] border border-border bg-card p-3" : "hidden"}>
        <h3 className="text-sm font-semibold text-foreground">{t("signatureTitle")}</h3>
        <SignaturePad
          key={padKey}
          active={step === "rules"}
          preview={signatureFrom === "phone" ? phonePreview : ""}
          ariaLabel={t("signArrived")}
          onChange={(blob) => {
            if (!blob) {
              setSignature(null);
              return;
            }
            signatureFromRef.current = "pad";
            setSignatureFrom("pad");
            setSignature(blob);
          }}
        />
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            signatureFromRef.current = "";
            setSignatureFrom("");
            setSignature(null);
            setPhonePreview("");
            setPadKey((value) => value + 1);
          }}
        >
          {t("clearSignature")}
        </Button>
        <div className="space-y-2">
          <Label htmlFor="child-signer">{t("signerName")}</Label>
          <Input id="child-signer" autoComplete="name" value={signerName} onChange={(event) => setSignerName(event.target.value)} />
        </div>
        <SignatureHandoffDesk
          active={step === "rules" && qrScreen}
          joinToken={token}
          proof={proof}
          firstName={guardianFirst}
          onTokenChange={(value) => {
            handoffTokenRef.current = value;
          }}
          onPhoneSignature={(blob, previewUrl) => {
            signatureFromRef.current = "phone";
            setSignatureFrom("phone");
            setSignature(blob);
            setPhonePreview(previewUrl);
          }}
          onResign={() => {
            signatureFromRef.current = "";
            setSignatureFrom("");
            setSignature(null);
            setPhonePreview("");
            setPadKey((value) => value + 1);
          }}
          onCancel={() => {
            if (signatureFromRef.current !== "phone") return;
            signatureFromRef.current = "";
            setSignatureFrom("");
            setSignature(null);
            setPhonePreview("");
            setPadKey((value) => value + 1);
          }}
        />
      </div>
      <WizardFooter sticky>
        <Button type="button" variant="outline" onClick={goBack}>
          <ArrowLeft aria-hidden />
          {step === "guardian" ? t("wizardLeave") : common("paginationPrevious")}
        </Button>
        {step === "review" ? (
          <Button type="button" variant="primary" onClick={sendApplication} disabled={busy}>
            <Send aria-hidden />
            {t("submitApplication")}
          </Button>
        ) : (
          <Button type="button" variant="primary" onClick={goNext}>
            {common("paginationNext")}
            <ArrowRight aria-hidden />
          </Button>
        )}
      </WizardFooter>
    </section>
  );
}

function PersonFields({
  idPrefix,
  countries,
  birthDate,
  sex,
  nationality,
  ssnCountry,
  ssn,
  onBirthDate,
  onSex,
  onNationality,
  onSsnCountry,
  onSsn,
}: {
  idPrefix: string;
  countries: { code: string; name: string }[];
  birthDate: string;
  sex: string;
  nationality: string;
  ssnCountry: string;
  ssn: string;
  onBirthDate: (value: string) => void;
  onSex: (value: string) => void;
  onNationality: (value: string) => void;
  onSsnCountry: (value: string) => void;
  onSsn: (value: string) => void;
}) {
  const t = useTranslations("Join");
  return (
    <>
      <div className="space-y-2">
        <Label htmlFor={`${idPrefix}-birth-date`}>{t("birthDate")}</Label>
        <Input id={`${idPrefix}-birth-date`} type="date" value={birthDate} onChange={(event) => onBirthDate(event.target.value)} />
        {birthDate && dobCode(birthDate) ? <p className="text-sm text-destructive">{t("dob_invalid")}</p> : null}
      </div>
      <div className="space-y-2">
        <Label htmlFor={`${idPrefix}-sex`}>{t("sex")}</Label>
        <select id={`${idPrefix}-sex`} className={fieldClass} value={sex} onChange={(event) => onSex(event.target.value)}>
          <option value="">{t("sexChoose")}</option>
          <option value="M">{t("sexMale")}</option>
          <option value="F">{t("sexFemale")}</option>
        </select>
      </div>
      <div className="space-y-2">
        <Label htmlFor={`${idPrefix}-nationality`}>{t("nationality")}</Label>
        <select id={`${idPrefix}-nationality`} className={fieldClass} value={nationality} onChange={(event) => onNationality(event.target.value)}>
          <option value="">{t("nationalityChoose")}</option>
          {countries.map((country) => (
            <option key={country.code} value={country.code}>{country.name}</option>
          ))}
        </select>
      </div>
      <div className="space-y-2">
        <Label htmlFor={`${idPrefix}-ssn-country`}>{t("ssnCountry")}</Label>
        <select id={`${idPrefix}-ssn-country`} className={fieldClass} value={ssnCountry} onChange={(event) => onSsnCountry(event.target.value)}>
          <option value="LU">{t("ssnLU")}</option>
          <option value="DE">{t("ssnDE")}</option>
          <option value="FR">{t("ssnFR")}</option>
          <option value="BE">{t("ssnBE")}</option>
        </select>
      </div>
      <div className="space-y-2 md:col-span-2">
        <Label htmlFor={`${idPrefix}-ssn`}>{t("ssnNumber")}</Label>
        <Input id={`${idPrefix}-ssn`} autoComplete="off" inputMode={ssnInputMode(ssnCountry)} value={ssn} onChange={(event) => onSsn(event.target.value)} />
      </div>
    </>
  );
}

function HealthAndConsent({
  idPrefix,
  locale,
  questions,
  healthNone,
  healthCodes,
  summary,
  consent,
  publication,
  medico,
  medicoRequirement,
  onHealthNone,
  onHealthCodes,
  onSummary,
  onConsent,
  onPublication,
  onMedico,
}: {
  idPrefix: string;
  locale: string;
  questions: JoinHealthQuestion[];
  healthNone: boolean;
  healthCodes: string[];
  summary: string;
  consent: boolean;
  publication: Publication;
  medico: File | null;
  medicoRequirement: Requirement;
  onHealthNone: (value: boolean) => void;
  onHealthCodes: (value: string[]) => void;
  onSummary: (value: string) => void;
  onConsent: (value: boolean) => void;
  onPublication: (value: Publication) => void;
  onMedico: (value: File | null) => void;
}) {
  const t = useTranslations("Join");
  return (
    <div className="space-y-3">
      <h3 className="text-sm font-semibold text-foreground">{t("wizardHealth")}</h3>
      {questions.map((question) => (
        <label key={question.code} className="flex items-start gap-2 text-sm text-foreground">
          <input
            type="checkbox"
            className="mt-1"
            checked={healthCodes.includes(question.code)}
            disabled={healthNone}
            onChange={(event) => {
              const next = event.target.checked
                ? [...healthCodes, question.code]
                : healthCodes.filter((code) => code !== question.code);
              onHealthCodes(next);
            }}
          />
          <span>{questionLabel(question, locale)}</span>
        </label>
      ))}
      <label className="flex items-start gap-2 text-sm text-foreground">
        <input type="checkbox" className="mt-1" checked={healthNone} onChange={(event) => onHealthNone(event.target.checked)} />
        <span>{t("healthNone")}</span>
      </label>
      {healthCodes.includes("other") ? (
        <div className="space-y-2">
          <Label htmlFor={`${idPrefix}-summary`}>{t("healthSummary")}</Label>
          <textarea
            id={`${idPrefix}-summary`}
            className="min-h-24 w-full rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 py-2 text-sm text-[var(--field-foreground)]"
            value={summary}
            onChange={(event) => onSummary(event.target.value)}
          />
        </div>
      ) : null}
      <label className="flex items-start gap-2 text-sm text-foreground">
        <input type="checkbox" className="mt-1" checked={consent} onChange={(event) => onConsent(event.target.checked)} />
        <span>{t("healthConsent")}</span>
      </label>
      <h3 className="text-sm font-semibold text-foreground">{t("publicationTitle")}</h3>
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" onClick={() => onPublication(Object.fromEntries(CHANNELS.map(([field]) => [field, true])))}>
          {t("publicationSelectAll")}
        </Button>
        <Button type="button" variant="outline" onClick={() => onPublication({})}>
          {t("publicationClear")}
        </Button>
      </div>
      {CHANNELS.map(([field, key]) => (
        <label key={field} className="flex items-start gap-2 text-sm text-foreground">
          <input
            type="checkbox"
            className="mt-1"
            checked={Boolean(publication[field])}
            onChange={(event) => onPublication({ ...publication, [field]: event.target.checked })}
          />
          <span>{t(key)}</span>
        </label>
      ))}
      {medicoRequirement !== "hidden" ? (
        <div className="space-y-2">
          <Label htmlFor={`${idPrefix}-medico`}>{t("medicoFile")}</Label>
          <JoinFileField id={`${idPrefix}-medico`} accept="image/*,.pdf" file={medico} onChange={onMedico} />
        </div>
      ) : null}
    </div>
  );
}
