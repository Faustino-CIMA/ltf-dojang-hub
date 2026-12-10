"use client";

import { ArrowLeft, ArrowRight, Send } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";

import { LuAddressFields, type AddressValue } from "@/components/clubmgmt/lu-address-fields";
import { ImportSuccessConfetti } from "@/components/import/import-success-confetti";
import { WizardFooter, WizardStepPills } from "@/components/import/wizard-chrome";
import { pathWithLocale } from "@/components/language-switcher";
import { clearJoinDraft, readJoinDraft, writeJoinDraft } from "@/components/join/join-draft";
import { JoinLanguageStep } from "@/components/join/join-language-step";
import { SignatureHandoffDesk, useSignatureQrScreen } from "@/components/join/signature-handoff-desk";
import { SignaturePad } from "@/components/join/signature-pad";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FieldLabel, JoinRequiredLegend, RequiredAsterisk } from "@/components/join/field-label";
import { Label } from "@/components/ui/label";
import { cancelSignatureHandoff, lookupJoinAddress, submitChildJoin } from "@/lib/clubmgmt-api";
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
  "child_required",
  "child_invalid",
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

type Step = "language" | "guardian" | "children" | "address" | "rules" | "review" | "done";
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
  publication: Publication;
};

const STEPS: Step[] = ["language", "guardian", "children", "address", "rules", "review"];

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
    publication: {},
  };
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
  onLeave,
}: {
  token: string;
  proof: string;
  email: string;
  clubName: string;
  onLeave: () => void;
}) {
  const t = useTranslations("Join");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);
  const pendingLocale = useRef("");
  const [step, setStep] = useState<Step>("language");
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
  const [guardianPublication, setGuardianPublication] = useState<Publication>({});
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
    const saved = readJoinDraft(token);
    if (saved?.kind === "child") {
      setStep((saved.step as Step) || "language");
      setGuardianLast(String(saved.guardianLast || ""));
      setGuardianFirst(String(saved.guardianFirst || ""));
      setGuardianMobile(String(saved.guardianMobile || ""));
      setRelation(String(saved.relation || ""));
      setAlsoJoining(Boolean(saved.alsoJoining));
      setGuardianBirth(String(saved.guardianBirth || ""));
      setGuardianSex(String(saved.guardianSex || ""));
      setGuardianNationality(String(saved.guardianNationality || ""));
      setGuardianSsnCountry(String(saved.guardianSsnCountry || "LU"));
      setGuardianSsn(String(saved.guardianSsn || ""));
      if (saved.guardianPublication && typeof saved.guardianPublication === "object") {
        setGuardianPublication(saved.guardianPublication as Publication);
      }
      if (Array.isArray(saved.children) && saved.children.length) setChildren(saved.children as Child[]);
      if (saved.address && typeof saved.address === "object") setAddress(saved.address as AddressValue);
      if (Array.isArray(saved.contacts)) setContacts(saved.contacts as Contact[]);
      setSignerName(String(saved.signerName || ""));
      const ink = saved.signature instanceof Blob ? saved.signature : null;
      setSignature(ink);
      const from = saved.signatureFrom === "phone" || saved.signatureFrom === "pad" ? saved.signatureFrom : "";
      setSignatureFrom(from);
      signatureFromRef.current = from;
      if (ink && from === "phone") setPhonePreview(URL.createObjectURL(ink));
    }
    setReady(true);
  }, [token]);

  useEffect(() => {
    if (!ready || step === "done") return;
    writeJoinDraft(token, {
      kind: "child",
      step,
      guardianLast,
      guardianFirst,
      guardianMobile,
      relation,
      alsoJoining,
      guardianBirth,
      guardianSex,
      guardianNationality,
      guardianSsnCountry,
      guardianSsn,
      guardianPublication,
      children,
      address,
      contacts,
      signerName,
      signature,
      signatureFrom,
    });
    const nextLocale = pendingLocale.current;
    if (nextLocale && nextLocale !== locale) {
      pendingLocale.current = "";
      router.push(pathWithLocale(pathname || "/", nextLocale));
    }
  }, [
    ready,
    token,
    step,
    guardianLast,
    guardianFirst,
    guardianMobile,
    relation,
    alsoJoining,
    guardianBirth,
    guardianSex,
    guardianNationality,
    guardianSsnCountry,
    guardianSsn,
    guardianPublication,
    children,
    address,
    contacts,
    signerName,
    signature,
    signatureFrom,
    locale,
    pathname,
    router,
  ]);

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

  function guardianError() {
    if (!guardianLast.trim() || !guardianFirst.trim() || !guardianMobile.trim() || !relation) return t("name_required");
    if (nameCode(guardianLast) || nameCode(guardianFirst)) return t((nameCode(guardianLast) || nameCode(guardianFirst)) as "name_invalid");
    if (phoneCode(guardianMobile)) return t("phone_invalid");
    if (!alsoJoining) return "";
    return personError(guardianBirth, guardianSex, guardianNationality, guardianSsnCountry, guardianSsn, true);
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
    if (!signerName.trim()) return t("signer_required");
    if (!signature) return t("signature_missing");
    return "";
  }

  function chooseLanguage(code: string) {
    setNotice("");
    pendingLocale.current = code;
    setStep("guardian");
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
      body.set(
        "guardian_publication",
        JSON.stringify({
          publish_social: Boolean(guardianPublication.publish_social),
          publish_webpage: Boolean(guardianPublication.publish_webpage),
          publish_print: Boolean(guardianPublication.publish_print),
        }),
      );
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
          publication: {
            publish_social: Boolean(child.publication.publish_social),
            publish_webpage: Boolean(child.publication.publish_webpage),
            publish_print: Boolean(child.publication.publish_print),
          },
        })),
      ),
    );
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
    body.set("communication_language", locale);
    body.set("signer_name", signerName);
    if (signature) body.set("signature", signature, "signature.png");
    setBusy(true);
    setNotice("");
    void submitChildJoin(token, body)
      .then(() => {
        clearJoinDraft(token);
        setStep("done");
      })
      .catch((error: unknown) => setNotice(explain(error)))
      .finally(() => setBusy(false));
  }

  if (!ready) return null;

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
      <JoinRequiredLegend />
      <WizardStepPills
        steps={[
          { id: "language", label: t("wizardLanguage") },
          { id: "guardian", label: t("wizardGuardian") },
          { id: "children", label: t("wizardChildren") },
          { id: "address", label: t("wizardAddress") },
          { id: "rules", label: t("wizardRules") },
          { id: "review", label: t("wizardReview") },
        ]}
        currentId={step}
      />
      <div key={step} className="wizard-step-in min-w-0 space-y-4 overflow-x-hidden rounded-[var(--radius-card)] border border-border bg-card p-3">
        {step === "language" ? <JoinLanguageStep onChoose={chooseLanguage} /> : null}
        {step === "guardian" ? (
          <div className="grid gap-4 md:grid-cols-2">
            <h2 className="text-lg font-semibold text-foreground md:col-span-2">{t("guardianTitle")}</h2>
            <div className="space-y-2">
              <FieldLabel htmlFor="guardian-last-name" required>{t("lastName")}</FieldLabel>
              <Input id="guardian-last-name" autoComplete="family-name" value={guardianLast} onChange={(event) => setGuardianLast(event.target.value)} />
              {guardianLast.trim() && nameCode(guardianLast) ? <p className="text-sm text-destructive">{t(nameCode(guardianLast) as "name_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="guardian-first-name" required>{t("firstName")}</FieldLabel>
              <Input id="guardian-first-name" autoComplete="given-name" value={guardianFirst} onChange={(event) => setGuardianFirst(event.target.value)} />
              {guardianFirst.trim() && nameCode(guardianFirst) ? <p className="text-sm text-destructive">{t(nameCode(guardianFirst) as "name_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="guardian-email">{t("emailLabel")}</Label>
              <p id="guardian-email" className="text-sm font-medium text-foreground">{email}</p>
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="guardian-mobile" required>{t("guardianMobile")}</FieldLabel>
              <Input id="guardian-mobile" type="tel" value={guardianMobile} onChange={(event) => setGuardianMobile(event.target.value)} />
              {guardianMobile.trim() && phoneCode(guardianMobile) ? <p className="text-sm text-destructive">{t("phone_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="guardian-relation" required>{t("childRelation")}</FieldLabel>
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
          <PublicationChoices publication={guardianPublication} onPublication={setGuardianPublication} />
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
                    <FieldLabel htmlFor={`child-${index}-last-name`} required>{t("lastName")}</FieldLabel>
                    <Input id={`child-${index}-last-name`} value={child.lastName} onChange={(event) => patchChild(index, { lastName: event.target.value })} />
                    {child.lastName.trim() && nameCode(child.lastName) ? <p className="text-sm text-destructive">{t(nameCode(child.lastName) as "name_invalid")}</p> : null}
                  </div>
                  <div className="space-y-2">
                    <FieldLabel htmlFor={`child-${index}-first-name`} required>{t("firstName")}</FieldLabel>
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
                <PublicationChoices
                  publication={child.publication}
                  onPublication={(value) => patchChild(index, { publication: value })}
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
              markCore
              postalError={postalProblem(address.postal_code, address.country || "LU") ? t("postal_code_invalid") : ""}
            />
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-foreground">{t("emergencyTitle")}</h3>
              <p className="text-sm text-muted">{t("emergencyOther")}</p>
              <p className="text-sm text-muted">{t("childRelationHint")}</p>
              {contacts.map((contact, index) => {
                const started = Boolean(contact.lastName || contact.firstName || contact.relation || contact.phone);
                return (
                <div key={index} className="space-y-2 rounded-[var(--radius-card)] border border-border p-3">
                  <FieldLabel htmlFor={`child-contact-last-${index}`} required={started}>{t("contactLast")}</FieldLabel>
                  <Input id={`child-contact-last-${index}`} value={contact.lastName} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, lastName: event.target.value } : row)))} />
                  <FieldLabel htmlFor={`child-contact-first-${index}`} required={started}>{t("contactFirst")}</FieldLabel>
                  <Input id={`child-contact-first-${index}`} value={contact.firstName} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, firstName: event.target.value } : row)))} />
                  <FieldLabel htmlFor={`child-contact-relation-${index}`} required={started}>{t("childRelation")}</FieldLabel>
                  <select id={`child-contact-relation-${index}`} className={fieldClass} value={contact.relation} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, relation: event.target.value } : row)))}>
                    <option value="">{t("relationChoose")}</option>
                    {CHILD_RELATIONS.map((item) => (
                      <option key={item} value={item}>{t(`childRelation_${item}`)}</option>
                    ))}
                  </select>
                  <FieldLabel htmlFor={`child-contact-phone-${index}`} required={started}>{t("contactPhone")}</FieldLabel>
                  <Input id={`child-contact-phone-${index}`} type="tel" value={contact.phone} onChange={(event) => setContacts((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, phone: event.target.value } : row)))} />
                </div>
                );
              })}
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
        <h3 className="text-sm font-semibold text-foreground">{t("signatureTitle")}<RequiredAsterisk /></h3>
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
          <FieldLabel htmlFor="child-signer" required>{t("signerName")}</FieldLabel>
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
          {step === "language" ? t("wizardLeave") : common("paginationPrevious")}
        </Button>
        {step === "language" ? null : step === "review" ? (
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
        <FieldLabel htmlFor={`${idPrefix}-birth-date`} required>{t("birthDate")}</FieldLabel>
        <Input id={`${idPrefix}-birth-date`} type="date" value={birthDate} onChange={(event) => onBirthDate(event.target.value)} />
        {birthDate && dobCode(birthDate) ? <p className="text-sm text-destructive">{t("dob_invalid")}</p> : null}
      </div>
      <div className="space-y-2">
        <FieldLabel htmlFor={`${idPrefix}-sex`} required>{t("sex")}</FieldLabel>
        <select id={`${idPrefix}-sex`} className={fieldClass} value={sex} onChange={(event) => onSex(event.target.value)}>
          <option value="">{t("sexChoose")}</option>
          <option value="M">{t("sexMale")}</option>
          <option value="F">{t("sexFemale")}</option>
        </select>
      </div>
      <div className="space-y-2">
        <FieldLabel htmlFor={`${idPrefix}-nationality`} required>{t("nationality")}</FieldLabel>
        <select id={`${idPrefix}-nationality`} className={fieldClass} value={nationality} onChange={(event) => onNationality(event.target.value)}>
          <option value="">{t("nationalityChoose")}</option>
          {countries.map((country) => (
            <option key={country.code} value={country.code}>{country.name}</option>
          ))}
        </select>
      </div>
      <div className="space-y-2">
        <FieldLabel htmlFor={`${idPrefix}-ssn-country`} required>{t("ssnCountry")}</FieldLabel>
        <select id={`${idPrefix}-ssn-country`} className={fieldClass} value={ssnCountry} onChange={(event) => onSsnCountry(event.target.value)}>
          <option value="LU">{t("ssnLU")}</option>
          <option value="DE">{t("ssnDE")}</option>
          <option value="FR">{t("ssnFR")}</option>
          <option value="BE">{t("ssnBE")}</option>
        </select>
      </div>
      <div className="space-y-2 md:col-span-2">
        <FieldLabel htmlFor={`${idPrefix}-ssn`} required>{t("ssnNumber")}</FieldLabel>
        <Input id={`${idPrefix}-ssn`} autoComplete="off" inputMode={ssnInputMode(ssnCountry)} value={ssn} onChange={(event) => onSsn(event.target.value)} />
      </div>
    </>
  );
}

function PublicationChoices({
  publication,
  onPublication,
}: {
  publication: Publication;
  onPublication: (value: Publication) => void;
}) {
  const t = useTranslations("Join");
  return (
    <div className="space-y-3">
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
    </div>
  );
}
