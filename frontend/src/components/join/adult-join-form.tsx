"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useLocale, useTranslations } from "next-intl";

import { LuAddressFields, type AddressValue } from "@/components/clubmgmt/lu-address-fields";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { lookupJoinAddress, submitAdultJoin, type JoinHealthQuestion } from "@/lib/clubmgmt-api";
import { formatDisplayDate } from "@/lib/date-display";
import { nationalityOptions } from "@/lib/nationalities";

const ADULT_ERRORS = [
  "age_child",
  "dob_invalid",
  "sex_invalid",
  "ssn_country",
  "ssn_invalid",
  "health_card",
  "birth_mismatch",
  "name_required",
  "nationality_invalid",
  "address_required",
  "phone_required",
  "contact_invalid",
  "rules_required",
  "rules_missing",
  "signature_missing",
  "signer_mismatch",
  "signer_required",
  "health_consent",
  "health_unknown",
  "health_conflict",
  "summary_required",
  "summary_refused",
  "rate_address",
  "photo_required",
  "medico_required",
  "photo_invalid",
  "medico_invalid",
  "file_too_large",
  "fernet_missing",
  "email_unverified",
  "rate_submit",
  "form_failed",
] as const;

const CHANNELS = [
  ["publish_facebook", "publishFacebook"],
  ["publish_instagram", "publishInstagram"],
  ["publish_x", "publishX"],
  ["publish_tiktok", "publishTiktok"],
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
type Requirement = "hidden" | "optional" | "required";

function questionLabel(question: JoinHealthQuestion, locale: string) {
  if (locale === "fr") return question.label_fr;
  if (locale === "de") return question.label_de;
  if (locale === "lb") return question.label_lb;
  return question.label_en;
}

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

function SignaturePad({ onChange }: { onChange: (blob: Blob | null) => void }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const moved = useRef(false);
  const size = useRef({ width: 1, height: 1, scale: 1 });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const scale = window.devicePixelRatio || 1;
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    size.current = { width, height, scale };
    canvas.width = Math.floor(width * scale);
    canvas.height = Math.floor(height * scale);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.lineWidth = 2;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = getComputedStyle(canvas).color;
  }, []);

  function point(event: React.PointerEvent<HTMLCanvasElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  function publish(canvas: HTMLCanvasElement) {
    if (typeof canvas.toBlob !== "function") {
      onChange(null);
      return;
    }
    canvas.toBlob((blob) => onChange(blob), "image/png");
  }

  return (
    <canvas
      ref={canvasRef}
      className="h-36 w-full touch-none rounded-[var(--radius-form)] border border-border bg-surface text-foreground"
      onPointerDown={(event) => {
        const canvas = canvasRef.current;
        const ctx = canvas?.getContext("2d");
        if (!canvas || !ctx) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        drawing.current = true;
        moved.current = false;
        const next = point(event);
        ctx.beginPath();
        ctx.moveTo(next.x, next.y);
      }}
      onPointerMove={(event) => {
        if (!drawing.current) return;
        const canvas = canvasRef.current;
        const ctx = canvas?.getContext("2d");
        if (!ctx) return;
        moved.current = true;
        const next = point(event);
        ctx.lineTo(next.x, next.y);
        ctx.stroke();
      }}
      onPointerUp={() => {
        const canvas = canvasRef.current;
        drawing.current = false;
        if (!canvas || !moved.current) {
          onChange(null);
          return;
        }
        publish(canvas);
      }}
      onPointerLeave={() => {
        if (!drawing.current) return;
        const canvas = canvasRef.current;
        drawing.current = false;
        if (!canvas || !moved.current) return;
        publish(canvas);
      }}
    />
  );
}

export function AdultJoinForm({
  token,
  proof,
  email,
  clubName,
  rulesVersion,
  photoRequirement,
  medicoRequirement,
  healthQuestions = [],
}: {
  token: string;
  proof: string;
  email: string;
  clubName: string;
  rulesVersion: number | null;
  photoRequirement: Requirement;
  medicoRequirement: Requirement;
  healthQuestions?: JoinHealthQuestion[];
}) {
  const t = useTranslations("Join");
  const locale = useLocale();
  const [path, setPath] = useState<"" | "adult" | "child">("");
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
  const [healthNone, setHealthNone] = useState(false);
  const [healthCodes, setHealthCodes] = useState<string[]>([]);
  const [summary, setSummary] = useState("");
  const lookupAddress = useCallback((postal: string, street = "") => lookupJoinAddress(token, postal, street), [token]);
  const [healthConsent, setHealthConsent] = useState(false);
  const [publication, setPublication] = useState<Record<string, boolean>>({});
  const [rulesAccepted, setRulesAccepted] = useState(false);
  const [signerName, setSignerName] = useState("");
  const [signature, setSignature] = useState<Blob | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);
  const [medico, setMedico] = useState<File | null>(null);
  const [padKey, setPadKey] = useState(0);
  const [notice, setNotice] = useState("");
  const [stored, setStored] = useState(false);
  const [busy, setBusy] = useState(false);
  const countries = nationalityOptions(locale);
  const current = path === "adult" ? "details" : "who";

  function explain(error: unknown) {
    const detail = error instanceof Error ? error.message : "";
    if ((ADULT_ERRORS as readonly string[]).includes(detail)) {
      return t(detail as (typeof ADULT_ERRORS)[number]);
    }
    return t("form_failed");
  }

  function clientError() {
    if (!lastName.trim() || !firstName.trim()) return t("name_required");
    if (!birthDate) return t("dob_invalid");
    if (sex !== "M" && sex !== "F") return t("sex_invalid");
    if (!nationality) return t("nationality_invalid");
    if (!ssnCountry) return t("ssn_country");
    if (!ssn.trim()) return t("ssn_invalid");
    if (!address.postal_code || !address.locality || !address.street || !address.house_number) return t("address_required");
    if (!phoneHome.trim() && !phoneMobile.trim()) return t("phone_required");
    for (const contact of contacts) {
      const started = contact.lastName || contact.firstName || contact.relation || contact.phone;
      if (started && (!contact.lastName.trim() || !contact.firstName.trim() || !contact.relation || !contact.phone.trim())) {
        return t("contact_invalid");
      }
    }
    const otherTicked = healthCodes.includes("other");
    if (otherTicked && !summary.trim()) return t("summary_required");
    if ((healthNone || healthCodes.length > 0 || summary.trim()) && !healthConsent) return t("health_consent");
    if (photoRequirement === "required" && !photo) return t("photo_required");
    if (medicoRequirement === "required" && !medico) return t("medico_required");
    if (rulesVersion == null) return t("rules_missing");
    if (!rulesAccepted) return t("rules_required");
    if (!signerName.trim()) return t("signer_required");
    if (!signature) return t("signature_missing");
    return "";
  }

  function updateContact(index: number, patch: Partial<Contact>) {
    setContacts((currentContacts) => currentContacts.map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)));
  }

  return (
    <section className="space-y-6 border-t border-border pt-4">
      <ol className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
        {(
          [
            ["club", "progressClub"],
            ["who", "progressWho"],
            ["details", "progressDetails"],
            ["sign", "progressSign"],
          ] as const
        ).map(([id, key]) => (
          <li key={id} aria-current={id === current ? "step" : undefined} className={id === current ? "font-semibold text-foreground" : "text-muted"}>
            {t(key)}
          </li>
        ))}
      </ol>

      <div className="space-y-3">
        <h2 className="text-sm font-semibold text-foreground">{t("whoTitle")}</h2>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button type="button" variant={path === "adult" ? "default" : "outline"} aria-pressed={path === "adult"} onClick={() => setPath("adult")}>
            {t("adultChoice")}
          </Button>
          <Button type="button" variant={path === "child" ? "default" : "outline"} aria-pressed={path === "child"} onClick={() => setPath("child")}>
            {t("childChoice")}
          </Button>
        </div>
        {path === "child" ? <p className="text-sm text-foreground">{t("childLater")}</p> : null}
      </div>

      {path === "adult" ? (
        <form
          className="space-y-6"
          onSubmit={(event) => {
            event.preventDefault();
            const problem = clientError();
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
            body.set("publication", JSON.stringify(publication));
            body.set("health_none", healthNone ? "true" : "false");
            body.set("health_codes", JSON.stringify(healthCodes));
            body.set("medical_summary", healthCodes.includes("other") ? summary : "");
            body.set("health_consent", healthConsent ? "true" : "false");
            body.set("rules_accepted", rulesAccepted ? "true" : "false");
            body.set("signer_name", signerName);
            if (signature) body.set("signature", signature, "signature.png");
            if (photo) body.set("photo", photo);
            if (medico) body.set("medico", medico);
            setBusy(true);
            setNotice("");
            void submitAdultJoin(token, body)
              .then(() => setStored(true))
              .catch((error: unknown) => setNotice(explain(error)))
              .finally(() => setBusy(false));
          }}
        >
          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-foreground">{t("detailsTitle")}</h2>
            <div className="space-y-2">
              <Label htmlFor="join-last-name">{t("lastName")}</Label>
              <Input id="join-last-name" autoComplete="family-name" value={lastName} onChange={(event) => setLastName(event.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-first-name">{t("firstName")}</Label>
              <Input id="join-first-name" autoComplete="given-name" value={firstName} onChange={(event) => setFirstName(event.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-birth-date">{t("birthDate")}</Label>
              <Input id="join-birth-date" type="date" value={birthDate} onChange={(event) => setBirthDate(event.target.value)} />
              {birthDate ? <p className="text-sm text-muted">{formatDisplayDate(birthDate)}</p> : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-sex">{t("sex")}</Label>
              <select id="join-sex" className={fieldClass} value={sex} onChange={(event) => setSex(event.target.value)}>
                <option value="">{t("sexChoose")}</option>
                <option value="M">{t("sexMale")}</option>
                <option value="F">{t("sexFemale")}</option>
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-nationality">{t("nationality")}</Label>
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
              <Label htmlFor="join-ssn-country">{t("ssnCountry")}</Label>
              <select id="join-ssn-country" className={fieldClass} value={ssnCountry} onChange={(event) => setSsnCountry(event.target.value)}>
                <option value="LU">{t("ssnLU")}</option>
                <option value="DE">{t("ssnDE")}</option>
                <option value="FR">{t("ssnFR")}</option>
                <option value="BE">{t("ssnBE")}</option>
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-ssn">{t("ssnNumber")}</Label>
              <Input id="join-ssn" autoComplete="off" value={ssn} onChange={(event) => setSsn(event.target.value)} />
            </div>
            <LuAddressFields idPrefix="join-address" value={address} onChange={setAddress} lookupAddress={lookupAddress} />
            <div className="space-y-2">
              <Label htmlFor="join-email-fixed">{t("emailLabel")}</Label>
              <p id="join-email-fixed" className="text-sm font-medium text-foreground">
                {email}
              </p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-phone-home">{t("phoneHome")}</Label>
              <Input id="join-phone-home" type="tel" autoComplete="tel" value={phoneHome} onChange={(event) => setPhoneHome(event.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="join-phone-mobile">{t("phoneMobile")}</Label>
              <Input id="join-phone-mobile" type="tel" autoComplete="tel" value={phoneMobile} onChange={(event) => setPhoneMobile(event.target.value)} />
            </div>
          </div>

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-foreground">{t("emergencyTitle")}</h2>
            <p className="text-sm text-muted">{t("emergencyPrimary")}</p>
            {contacts.map((contact, index) => (
              <div key={index} className="space-y-2 rounded-[var(--radius-card)] border border-border p-3">
                <Label htmlFor={`join-contact-last-${index}`}>{t("contactLast")}</Label>
                <Input id={`join-contact-last-${index}`} value={contact.lastName} onChange={(event) => updateContact(index, { lastName: event.target.value })} />
                <Label htmlFor={`join-contact-first-${index}`}>{t("contactFirst")}</Label>
                <Input id={`join-contact-first-${index}`} value={contact.firstName} onChange={(event) => updateContact(index, { firstName: event.target.value })} />
                <Label htmlFor={`join-contact-relation-${index}`}>{t("contactRelation")}</Label>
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
                <Label htmlFor={`join-contact-phone-${index}`}>{t("contactPhone")}</Label>
                <Input id={`join-contact-phone-${index}`} type="tel" value={contact.phone} onChange={(event) => updateContact(index, { phone: event.target.value })} />
                <Button type="button" variant="outline" onClick={() => setContacts((currentContacts) => currentContacts.filter((_, rowIndex) => rowIndex !== index))}>
                  {t("removeContact")}
                </Button>
              </div>
            ))}
            {contacts.length < 3 ? (
              <Button
                type="button"
                variant="outline"
                onClick={() => setContacts((currentContacts) => [...currentContacts, { lastName: "", firstName: "", relation: "", phone: "" }])}
              >
                {t("addContact")}
              </Button>
            ) : null}
          </div>

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-foreground">{t("healthTitle")}</h2>
            {healthQuestions.map((question) => (
              <label key={question.code} className="flex items-start gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={healthCodes.includes(question.code)}
                  disabled={healthNone}
                  onChange={(event) => {
                    const checked = event.target.checked;
                    setHealthNone(false);
                    setHealthCodes((current) => {
                      const next = checked ? [...current, question.code] : current.filter((code) => code !== question.code);
                      if (!next.includes("other")) setSummary("");
                      return next;
                    });
                  }}
                />
                <span>{questionLabel(question, locale)}</span>
              </label>
            ))}
            <label className="flex items-start gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                className="mt-1"
                checked={healthNone}
                onChange={(event) => {
                  const checked = event.target.checked;
                  setHealthNone(checked);
                  if (checked) {
                    setHealthCodes([]);
                    setSummary("");
                  }
                }}
              />
              <span>{t("healthNone")}</span>
            </label>
            {healthCodes.includes("other") ? (
              <div className="space-y-2">
                <Label htmlFor="join-summary">{t("healthSummary")}</Label>
                <textarea
                  id="join-summary"
                  className="min-h-24 w-full rounded-[var(--radius-form)] border border-border bg-[var(--field-background)] px-3 py-2 text-sm text-[var(--field-foreground)]"
                  value={summary}
                  onChange={(event) => setSummary(event.target.value)}
                />
                <p className="text-sm text-muted">{t("healthSummaryHint")}</p>
              </div>
            ) : null}
            <label className="flex items-start gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                className="mt-1"
                checked={healthConsent}
                onChange={(event) => setHealthConsent(event.target.checked)}
              />
              <span>{t("healthConsent")}</span>
            </label>
            {medicoRequirement !== "hidden" ? (
              <div className="space-y-2">
                <a className="text-sm text-link" href="https://sports.public.lu/fr/programs/medico-sportif.html">
                  {t("medicoLink")}
                </a>
                <Label htmlFor="join-medico">{t("medicoFile")}</Label>
                <Input id="join-medico" type="file" accept="image/*,.pdf" onChange={(event) => setMedico(event.target.files?.[0] ?? null)} />
              </div>
            ) : null}
          </div>

          {photoRequirement !== "hidden" ? (
            <div className="space-y-2">
              <Label htmlFor="join-photo">{t("photoFile")}</Label>
              <Input id="join-photo" type="file" accept="image/*" onChange={(event) => setPhoto(event.target.files?.[0] ?? null)} />
            </div>
          ) : null}

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-foreground">{t("publicationTitle")}</h2>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setPublication(Object.fromEntries(CHANNELS.map(([field]) => [field, true])))}
              >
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

          <div className="space-y-3">
            <h2 className="text-sm font-semibold text-foreground">{t("signatureTitle")}</h2>
            {rulesVersion == null ? (
              <p className="text-sm text-foreground">{t("rules_missing")}</p>
            ) : (
              <label className="flex items-start gap-2 text-sm text-foreground">
                <input type="checkbox" className="mt-1" checked={rulesAccepted} onChange={(event) => setRulesAccepted(event.target.checked)} />
                <span>{t("rulesAccept", { club: clubName, version: rulesVersion })}</span>
              </label>
            )}
            <p className="text-sm text-muted">{t("signerHint")}</p>
            <SignaturePad key={padKey} onChange={setSignature} />
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                setSignature(null);
                setPadKey((value) => value + 1);
              }}
            >
              {t("clearSignature")}
            </Button>
            <div className="space-y-2">
              <Label htmlFor="join-signer">{t("signerName")}</Label>
              <Input id="join-signer" autoComplete="name" value={signerName} onChange={(event) => setSignerName(event.target.value)} />
            </div>
          </div>

          {notice ? <p className="text-sm text-destructive">{notice}</p> : null}
          {stored ? <p className="text-sm text-foreground">{t("application_stored")}</p> : null}
          <Button type="submit" disabled={busy || stored}>
            {t("submitApplication")}
          </Button>
        </form>
      ) : null}
    </section>
  );
}
