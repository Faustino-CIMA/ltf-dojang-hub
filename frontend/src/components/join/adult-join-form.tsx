"use client";

import { ArrowLeft, ArrowRight, Send } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";

import { LuAddressFields, type AddressValue } from "@/components/clubmgmt/lu-address-fields";
import { ImportSuccessConfetti } from "@/components/import/import-success-confetti";
import { WizardFooter, WizardStepPills } from "@/components/import/wizard-chrome";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FieldLabel, JoinRequiredLegend, RequiredAsterisk } from "@/components/join/field-label";
import { Label } from "@/components/ui/label";
import { pathWithLocale } from "@/components/language-switcher";
import { clearJoinDraft, readJoinDraft, writeJoinDraft } from "@/components/join/join-draft";
import { JoinLanguageStep } from "@/components/join/join-language-step";
import { SignaturePad } from "@/components/join/signature-pad";
import { SignatureHandoffDesk, useSignatureQrScreen } from "@/components/join/signature-handoff-desk";
import { cancelSignatureHandoff, lookupJoinAddress, submitAdultJoin } from "@/lib/clubmgmt-api";
import { formatDisplayDate } from "@/lib/date-display";
import { nationalityOptions } from "@/lib/nationalities";
import { joinSsnError, ssnInputMode } from "@/lib/ssn-check";
import { dobCode, nameCode, phoneCode, postalProblem } from "@/lib/person-data";

const ADULT_ERRORS = [
  "age_child",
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
  "phone_required",
  "contact_invalid",
  "rules_required",
  "rules_missing",
  "signature_missing",
  "signer_mismatch",
  "signer_required",
  "rate_address",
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

const RELATIONS = [
  "father",
  "mother",
  "grandfather",
  "grandmother",
  "uncle",
  "aunt",
  "brother",
  "sister",
  "guardian",
  "partner",
  "spouse",
  "other",
] as const;

type Contact = { lastName: string; firstName: string; relation: string; phone: string };
type JoinStep = "language" | "about" | "address" | "rules" | "review" | "done";

const JOIN_STEPS: JoinStep[] = ["language", "about", "address", "rules", "review"];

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

export function AdultJoinForm({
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
  const [step, setStep] = useState<JoinStep>("language");
  const [lastName, setLastName] = useState("");
  const [firstName, setFirstName] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [sex, setSex] = useState("");
  const [nationality, setNationality] = useState("");
  const [ssnCountry, setSsnCountry] = useState("LU");
  const [ssn, setSsn] = useState("");
  const [address, setAddress] = useState<AddressValue>(emptyAddress);
  const [phoneHome, setPhoneHome] = useState("");
  const [phoneMobile, setPhoneMobile] = useState("");
  const [contacts, setContacts] = useState<Contact[]>([]);
  const lookupAddress = useCallback((postal: string, street = "") => lookupJoinAddress(token, postal, street), [token]);
  const [publication, setPublication] = useState<Record<string, boolean>>({});
  const [signerName, setSignerName] = useState("");
  const [signature, setSignature] = useState<Blob | null>(null);
  const [signatureFrom, setSignatureFrom] = useState<"" | "pad" | "phone">("");
  const [phonePreview, setPhonePreview] = useState("");
  const signatureFromRef = useRef<"" | "pad" | "phone">("");
  const qrScreen = useSignatureQrScreen();
  const handoffTokenRef = useRef("");
  useEffect(() => {
    const saved = readJoinDraft(token);
    if (saved?.kind === "adult") {
      setStep((saved.step as JoinStep) || "language");
      setLastName(String(saved.lastName || ""));
      setFirstName(String(saved.firstName || ""));
      setBirthDate(String(saved.birthDate || ""));
      setSex(String(saved.sex || ""));
      setNationality(String(saved.nationality || ""));
      setSsnCountry(String(saved.ssnCountry || "LU"));
      setSsn(String(saved.ssn || ""));
      if (saved.address && typeof saved.address === "object") setAddress(saved.address as AddressValue);
      setPhoneHome(String(saved.phoneHome || ""));
      setPhoneMobile(String(saved.phoneMobile || ""));
      if (Array.isArray(saved.contacts)) setContacts(saved.contacts as Contact[]);
      if (saved.publication && typeof saved.publication === "object") setPublication(saved.publication as Record<string, boolean>);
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
      kind: "adult",
      step,
      lastName,
      firstName,
      birthDate,
      sex,
      nationality,
      ssnCountry,
      ssn,
      address,
      phoneHome,
      phoneMobile,
      contacts,
      publication,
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
    lastName,
    firstName,
    birthDate,
    sex,
    nationality,
    ssnCountry,
    ssn,
    address,
    phoneHome,
    phoneMobile,
    contacts,
    publication,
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

  function rememberPhone(blob: Blob, previewUrl: string) {
    signatureFromRef.current = "phone";
    setSignatureFrom("phone");
    setSignature(blob);
    setPhonePreview(previewUrl);
  }

  function rememberPad(blob: Blob | null) {
    if (!blob) {
      setSignature(null);
      return;
    }
    signatureFromRef.current = "pad";
    setSignatureFrom("pad");
    setSignature(blob);
  }

  function clearPhonePreview() {
    setPhonePreview("");
  }
  const [padKey, setPadKey] = useState(0);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const countries = nationalityOptions(locale);
  const stepIndex = JOIN_STEPS.indexOf(step === "done" ? "review" : step);
  const answersStarted =
    step !== "done" &&
    Boolean(
      lastName.trim() ||
        firstName.trim() ||
        birthDate ||
        sex ||
        nationality ||
        ssn.trim() ||
        address.postal_code ||
        address.locality ||
        address.street ||
        address.house_number ||
        address.line2 ||
        phoneHome.trim() ||
        phoneMobile.trim() ||
        contacts.some((contact) => contact.lastName || contact.firstName || contact.relation || contact.phone) ||
        signerName.trim() ||
        signature ||
        Object.values(publication).some(Boolean),
    );
  useEffect(() => {
    if (!answersStarted) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = t("joinLeaveWarning");
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [answersStarted, t]);

  function explain(error: unknown) {
    const detail = error instanceof Error ? error.message : "";
    if ((ADULT_ERRORS as readonly string[]).includes(detail)) {
      return t(detail as (typeof ADULT_ERRORS)[number]);
    }
    return t("form_failed");
  }

  function aboutError() {
    if (!lastName.trim() || !firstName.trim()) return t("name_required");
    if (nameCode(lastName)) return t(nameCode(lastName) as "name_invalid");
    if (nameCode(firstName)) return t(nameCode(firstName) as "name_invalid");
    if (!birthDate) return t("dob_invalid");
    if (dobCode(birthDate)) return t("dob_invalid");
    if (sex !== "M" && sex !== "F") return t("sex_invalid");
    if (!nationality) return t("nationality_invalid");
    if (!ssnCountry) return t("ssn_country");
    const numberError = joinSsnError(ssnCountry, ssn, birthDate);
    if (numberError) return t(numberError);
    if (!phoneHome.trim() && !phoneMobile.trim()) return t("phone_required");
    if (phoneCode(phoneHome) || phoneCode(phoneMobile)) return t("phone_invalid");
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

  function addressError() {
    if (!address.postal_code || !address.locality || !address.street || !address.house_number) return t("address_required");
    if (postalProblem(address.postal_code, address.country || "LU")) return t("postal_code_invalid");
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
    setStep("about");
  }

  function stepError(which: JoinStep) {
    if (which === "about") return aboutError();
    if (which === "address") return addressError();
    if (which === "rules") return rulesError();
    return "";
  }

  function updateContact(index: number, patch: Partial<Contact>) {
    setContacts((currentContacts) => currentContacts.map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)));
  }

  function goNext() {
    const problem = stepError(step);
    if (problem) {
      setNotice(problem);
      return;
    }
    setNotice("");
    const next = JOIN_STEPS[stepIndex + 1];
    if (next) setStep(next);
  }

  function goBack() {
    setNotice("");
    if (stepIndex <= 0) {
      onLeave();
      return;
    }
    const previous = JOIN_STEPS[stepIndex - 1];
    if (previous) setStep(previous);
  }

  function sendApplication() {
    const problem = rulesError() || addressError() || aboutError();
    if (problem) {
      setNotice(problem);
      return;
    }
    const body = new FormData();
    body.set("proof", proof);
    body.set("last_name", lastName);
    body.set("first_name", firstName);
    body.set("date_of_birth", birthDate);
    body.set("sex", sex);
    body.set("nationality", nationality);
    body.set("ssn_country", ssnCountry);
    body.set("social_security_number", ssn);
    body.set("address", JSON.stringify(address));
    body.set("phone_home", phoneHome);
    body.set("phone_mobile", phoneMobile);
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
    body.set(
      "publication",
      JSON.stringify({
        publish_social: Boolean(publication.publish_social),
        publish_webpage: Boolean(publication.publish_webpage),
        publish_print: Boolean(publication.publish_print),
      }),
    );
    body.set("communication_language", locale);
    body.set("signer_name", signerName);
    if (signature) body.set("signature", signature, "signature.png");
    setBusy(true);
    setNotice("");
    void submitAdultJoin(token, body)
      .then(() => {
        clearJoinDraft(token);
        setStep("done");
      })
      .catch((error: unknown) => setNotice(explain(error)))
      .finally(() => setBusy(false));
  }

  if (!ready) return null;

  const pills = [
    { id: "language", label: t("wizardLanguage") },
    { id: "about", label: t("wizardAbout") },
    { id: "address", label: t("wizardAddress") },
    { id: "rules", label: t("wizardRules") },
    { id: "review", label: t("wizardReview") },
  ];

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
      <WizardStepPills steps={pills} currentId={step} />
      <div key={step} className="wizard-step-in min-w-0 space-y-4 overflow-x-hidden rounded-[var(--radius-card)] border border-border bg-card p-3">
        {step === "language" ? <JoinLanguageStep onChoose={chooseLanguage} /> : null}
        {step === "about" ? (
          <div className="grid gap-4 md:grid-cols-2">
            <h2 className="text-lg font-semibold text-foreground md:col-span-2">{t("wizardAbout")}</h2>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-last-name" required>{t("lastName")}</FieldLabel>
              <Input id="join-last-name" autoComplete="family-name" value={lastName} onChange={(event) => setLastName(event.target.value)} />
              {lastName.trim() && nameCode(lastName) ? <p className="text-sm text-destructive">{t(nameCode(lastName) as "name_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-first-name" required>{t("firstName")}</FieldLabel>
              <Input id="join-first-name" autoComplete="given-name" value={firstName} onChange={(event) => setFirstName(event.target.value)} />
              {firstName.trim() && nameCode(firstName) ? <p className="text-sm text-destructive">{t(nameCode(firstName) as "name_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-birth-date" required>{t("birthDate")}</FieldLabel>
              <Input id="join-birth-date" type="date" value={birthDate} onChange={(event) => setBirthDate(event.target.value)} />
              {birthDate && dobCode(birthDate) ? <p className="text-sm text-destructive">{t("dob_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-sex" required>{t("sex")}</FieldLabel>
              <select id="join-sex" className={fieldClass} value={sex} onChange={(event) => setSex(event.target.value)}>
                <option value="">{t("sexChoose")}</option>
                <option value="M">{t("sexMale")}</option>
                <option value="F">{t("sexFemale")}</option>
              </select>
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-nationality" required>{t("nationality")}</FieldLabel>
              <select id="join-nationality" className={fieldClass} value={nationality} onChange={(event) => setNationality(event.target.value)}>
                <option value="">{t("nationalityChoose")}</option>
                {countries.map((country) => (
                  <option key={country.code} value={country.code}>
                    {country.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-ssn-country" required>{t("ssnCountry")}</FieldLabel>
              <select id="join-ssn-country" className={fieldClass} value={ssnCountry} onChange={(event) => setSsnCountry(event.target.value)}>
                <option value="LU">{t("ssnLU")}</option>
                <option value="DE">{t("ssnDE")}</option>
                <option value="FR">{t("ssnFR")}</option>
                <option value="BE">{t("ssnBE")}</option>
              </select>
            </div>
            <div className="space-y-2">
              <FieldLabel htmlFor="join-ssn" required>{t("ssnNumber")}</FieldLabel>
              <Input
                id="join-ssn"
                autoComplete="off"
                inputMode={ssnInputMode(ssnCountry)}
                value={ssn}
                onChange={(event) => setSsn(event.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-email-fixed">{t("emailLabel")}</Label>
              <p id="join-email-fixed" className="text-sm font-medium text-foreground">
                {email}
              </p>
            </div>
            <p className="text-sm text-foreground md:col-span-2">{t("phoneEither")}</p>
            <div className="space-y-2">
              <Label htmlFor="join-phone-home">{t("phoneHome")}</Label>
              <Input id="join-phone-home" type="tel" autoComplete="tel" value={phoneHome} onChange={(event) => setPhoneHome(event.target.value)} />
              {phoneHome.trim() && phoneCode(phoneHome) ? <p className="text-sm text-destructive">{t("phone_invalid")}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-phone-mobile">{t("phoneMobile")}</Label>
              <Input id="join-phone-mobile" type="tel" autoComplete="tel" value={phoneMobile} onChange={(event) => setPhoneMobile(event.target.value)} />
              {phoneMobile.trim() && phoneCode(phoneMobile) ? <p className="text-sm text-destructive">{t("phone_invalid")}</p> : null}
            </div>
            <div className="space-y-3 md:col-span-2">
              <h3 className="text-sm font-semibold text-foreground">{t("emergencyTitle")}</h3>
              <p className="text-sm text-muted">{t("emergencyPrimary")}</p>
              {contacts.map((contact, index) => {
                const started = Boolean(contact.lastName || contact.firstName || contact.relation || contact.phone);
                return (
                <div key={index} className="space-y-2 rounded-[var(--radius-card)] border border-border p-3">
                  <FieldLabel htmlFor={`join-contact-last-${index}`} required={started}>{t("contactLast")}</FieldLabel>
                  <Input id={`join-contact-last-${index}`} value={contact.lastName} onChange={(event) => updateContact(index, { lastName: event.target.value })} />
                  {contact.lastName.trim() && nameCode(contact.lastName) ? <p className="text-sm text-destructive">{t(nameCode(contact.lastName) as "name_invalid")}</p> : null}
                  <FieldLabel htmlFor={`join-contact-first-${index}`} required={started}>{t("contactFirst")}</FieldLabel>
                  <Input id={`join-contact-first-${index}`} value={contact.firstName} onChange={(event) => updateContact(index, { firstName: event.target.value })} />
                  {contact.firstName.trim() && nameCode(contact.firstName) ? <p className="text-sm text-destructive">{t(nameCode(contact.firstName) as "name_invalid")}</p> : null}
                  <FieldLabel htmlFor={`join-contact-relation-${index}`} required={started}>{t("contactRelation")}</FieldLabel>
                  <select
                    id={`join-contact-relation-${index}`}
                    className={fieldClass}
                    value={contact.relation}
                    onChange={(event) => updateContact(index, { relation: event.target.value })}
                  >
                    <option value="">{t("relationChoose")}</option>
                    {RELATIONS.map((relation) => (
                      <option key={relation} value={relation}>
                        {t(`relation_${relation}`)}
                      </option>
                    ))}
                  </select>
                  <FieldLabel htmlFor={`join-contact-phone-${index}`} required={started}>{t("contactPhone")}</FieldLabel>
                  <Input id={`join-contact-phone-${index}`} type="tel" value={contact.phone} onChange={(event) => updateContact(index, { phone: event.target.value })} />
                  {contact.phone.trim() && phoneCode(contact.phone) ? <p className="text-sm text-destructive">{t("phone_invalid")}</p> : null}
                  <Button type="button" variant="outline" onClick={() => setContacts((currentContacts) => currentContacts.filter((_, rowIndex) => rowIndex !== index))}>
                    {t("removeContact")}
                  </Button>
                </div>
                );
              })}
              {contacts.length < 3 ? (
                <Button type="button" variant="outline" onClick={() => setContacts((currentContacts) => [...currentContacts, { lastName: "", firstName: "", relation: "", phone: "" }])}>
                  {t("addContact")}
                </Button>
              ) : null}
            </div>
          </div>
        ) : null}

        {step === "address" ? (
          <div className="space-y-3">
            <h2 className="text-lg font-semibold text-foreground">{t("wizardAddress")}</h2>
            <LuAddressFields
              idPrefix="join-address"
              value={address}
              onChange={setAddress}
              lookupAddress={lookupAddress}
              markCore
              postalError={postalProblem(address.postal_code, address.country || "LU") ? t("postal_code_invalid") : ""}
            />
          </div>
        ) : null}

        {step === "rules" ? (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold text-foreground">{t("wizardRules")}</h2>
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-foreground">{t("publicationTitle")}</h3>
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="outline" onClick={() => setPublication(Object.fromEntries(CHANNELS.map(([field]) => [field, true])))}>
                  {t("publicationSelectAll")}
                </Button>
                <Button type="button" variant="outline" onClick={() => setPublication({})}>
                  {t("publicationClear")}
                </Button>
              </div>
              {CHANNELS.map(([field, key]) => (
                <label key={field} className="flex items-start gap-2 text-sm text-foreground">
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={Boolean(publication[field])}
                    onChange={(event) => setPublication((currentPublication) => ({ ...currentPublication, [field]: event.target.checked }))}
                  />
                  <span>{t(key)}</span>
                </label>
              ))}
            </div>
          </div>
        ) : null}

        {step === "review" ? (
          <div className="space-y-3 text-sm text-foreground">
            <h2 className="text-lg font-semibold">{t("wizardReview")}</h2>
            <p>
              <span className="text-muted">{t("reviewName")}: </span>
              {lastName} {firstName}
            </p>
            <p>
              <span className="text-muted">{t("reviewBirth")}: </span>
              {birthDate ? formatDisplayDate(birthDate) : ""}
            </p>
            <p>
              <span className="text-muted">{t("wizardSsnHidden")}: </span>
              {ssn.trim() ? "•••••••••••••" : ""}
            </p>
            <p>
              <span className="text-muted">{t("reviewPhone")}: </span>
              {[phoneMobile, phoneHome].filter(Boolean).join(", ")}
            </p>
            <p>
              <span className="text-muted">{t("reviewAddress")}: </span>
              {[address.house_number, address.street, address.postal_code, address.locality].filter(Boolean).join(", ")}
            </p>
          </div>
        ) : null}
        {notice ? <p className="text-sm text-destructive">{notice}</p> : null}
      </div>
      <div className={step === "rules" ? "space-y-4 rounded-[var(--radius-card)] border border-border bg-card p-3" : "hidden"}>
        <div className="min-w-0 space-y-3">
          <h3 className="text-sm font-semibold text-foreground">{t("signatureTitle")}<RequiredAsterisk /></h3>
          <p className="text-sm text-muted">{t("signerHint")}</p>
          <SignaturePad
            key={padKey}
            active={step === "rules"}
            preview={signatureFrom === "phone" ? phonePreview : ""}
            ariaLabel={t("signArrived")}
            onChange={rememberPad}
          />
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              signatureFromRef.current = "";
              setSignatureFrom("");
              setSignature(null);
              clearPhonePreview();
              setPadKey((value) => value + 1);
            }}
          >
            {t("clearSignature")}
          </Button>
          <div className="space-y-2">
            <FieldLabel htmlFor="join-signer" required>{t("signerName")}</FieldLabel>
            <Input id="join-signer" autoComplete="name" value={signerName} onChange={(event) => setSignerName(event.target.value)} />
          </div>
        </div>
        <SignatureHandoffDesk
            active={step === "rules" && qrScreen}
            joinToken={token}
            proof={proof}
            firstName={firstName}
            onTokenChange={(value) => {
              handoffTokenRef.current = value;
            }}
            onPhoneSignature={rememberPhone}
            onResign={() => {
              signatureFromRef.current = "";
              setSignatureFrom("");
              setSignature(null);
              clearPhonePreview();
              setPadKey((value) => value + 1);
            }}
            onCancel={() => {
              if (signatureFromRef.current !== "phone") return;
              signatureFromRef.current = "";
              setSignatureFrom("");
              setSignature(null);
              clearPhonePreview();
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
