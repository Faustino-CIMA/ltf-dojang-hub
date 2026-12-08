"use client";

import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { Hand, Mail, Pencil, Send, Trash2, ExternalLink, User } from "lucide-react";

import { FieldLock } from "@/components/members/field-lock";
import { ManualVerifyControl } from "@/components/members/manual-verify-control";
import { SecretNumberField } from "@/components/members/secret-number-field";
import { isMaskedSecretNumber } from "@/lib/mask-secret";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ActionNotices, FormPanel } from "@/components/ui/list-page-chrome";
import { PopoverSelect } from "@/components/ui/popover-select";
import { RowActionMenu } from "@/components/ui/row-action-menu";
import { SidePanel } from "@/components/ui/side-panel";
import { MediaConsentBadge } from "@/components/members/media-consent-badge";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDisplayDate } from "@/lib/date-display";
import { formatFullName } from "@/lib/person-name";
import { sanitizeStoredNumber } from "@/lib/card-read";
import { apiErrorField } from "@/lib/api";
import { ssnFieldLabel } from "@/lib/ssn-field-error";
import {
  convertPersonToMember,
  findContactMemberMatches,
  linkContact,
  type ContactMemberMatch,
  createCheckup,
  getMemberRecord,
  listCheckups,
  listContacts,
  listFees,
  saveMemberRecord,
  updateContact,
  updatePerson,
  type MemberContactRow,
  type MemberRecord,
} from "@/lib/clubmgmt-api";
import {
  InvoiceAddressChoices,
  InvoiceAddressMark,
  invoiceAddressSaveMessage,
  markSingleInvoiceAddress,
} from "@/components/clubmgmt/invoice-address-mark";
import { LuAddressFields, type AddressValue } from "@/components/clubmgmt/lu-address-fields";
import { PostalAddressBlock } from "@/components/clubmgmt/postal-address-block";
import { postalAddressLines, shownDelivery } from "@/lib/postal-address";
import {
  nationalityCodeFromStored,
  nationalityLabel,
  nationalityOptions,
  normalizePhoneLabel,
  PHONE_LABELS,
} from "@/lib/nationalities";
import { formatFirstName, formatLastName } from "@/lib/person-name";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

const RELATIONS = ["father", "mother", "grandfather", "grandmother", "uncle", "aunt", "brother", "sister", "guardian", "partner", "spouse", "other", "grandparent", "aunt_uncle", "sibling", "family_friend"] as const;
const PARENT_RELATIONS = new Set(["father", "mother", "guardian", "grandfather", "grandmother"]);
const NONE_VALUE = "none";

type ListKind = "email" | "phone" | "address" | "checkup" | "contact";

type Props = {
  memberId: number;
  clubId: number;
  overviewEmail?: string;
  numberLocked?: boolean;
  canMarkVerified?: boolean;
  onVerified?: () => void;
};

const emptyAddress = (): AddressValue => ({
  postal_code: "",
  locality: "",
  street: "",
  house_number: "",
  line2: "",
  country: "LU",
  use_for_invoice: false,
});

function DeliveryNote({ record }: { record: MemberRecord }) {
  const t = useTranslations("ClubMgmt");
  const locale = useLocale();
  const choice = shownDelivery(record.invoice_delivery);
  const invoiceEmail = record.emails.find((row) => row.use_for_invoice && row.email.trim())?.email
    || record.emails.find((row) => row.email.trim())?.email;
  const invoiceAddress = record.addresses.find((row) => row.use_for_invoice)
    || record.addresses.find((row) => row.street || row.postal_code || row.locality);
  if (choice === "email") {
    return (
      <p className="mt-3 text-sm text-muted">
        {invoiceEmail ? t("deliveryPreviewEmail", { email: invoiceEmail }) : t("deliveryPreviewEmailMissing")}
      </p>
    );
  }
  if (choice === "hand") {
    return <p className="mt-3 text-sm text-muted">{t("deliveryPreviewHand", { name: record.member_name })}</p>;
  }
  if (!invoiceAddress) {
    return <p className="mt-3 text-sm text-muted">{t("deliveryPreviewPostMissing")}</p>;
  }
  return (
    <div className="mt-3 space-y-2">
      <p className="text-sm text-muted">{t("deliveryPreviewPost")}</p>
      <PostalAddressBlock address={invoiceAddress} locale={locale} />
    </div>
  );
}

function DraftActions({
  onSave,
  onCancel,
  saving,
  saveLabel,
  cancelLabel,
}: {
  onSave: () => void;
  onCancel: () => void;
  saving: boolean;
  saveLabel: string;
  cancelLabel: string;
}) {
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      <Button type="button" variant="primary" disabled={saving} onClick={onSave}>
        {saveLabel}
      </Button>
      <Button type="button" variant="outline" disabled={saving} onClick={onCancel}>
        {cancelLabel}
      </Button>
    </div>
  );
}

export function NationalityField({
  label,
  value,
  onChange,
  noneLabel,
  locale,
  icon,
}: {
  label: string;
  value: string;
  onChange: (next: string) => void;
  noneLabel: string;
  locale: string;
  icon?: ReactNode;
}) {
  const options = useMemo(() => {
    const listed = nationalityOptions(locale);
    const stored = nationalityCodeFromStored(value);
    if (stored && !listed.some((row) => row.code === stored)) {
      return [{ code: stored, name: nationalityLabel(stored, locale) }, ...listed];
    }
    return listed;
  }, [locale, value]);
  const selected = nationalityCodeFromStored(value) || NONE_VALUE;

  return (
    <div className="space-y-2">
      <div className="flex min-h-[var(--control-height)] items-center gap-2">
        {icon}
        <Label className="w-auto">{label}</Label>
      </div>
      <Select
        value={selected}
        onValueChange={(next) => {
          // The option list is not mounted while the menu is closed. The hidden
          // select then reports an empty value and would wipe a stored nationality.
          if (!next) {
            return;
          }
          onChange(next === NONE_VALUE ? "" : next);
        }}
        modal={false}
      >
        <SelectTrigger className="w-full">
          <SelectValue placeholder={label} />
        </SelectTrigger>
        <SelectContent position="popper">
          <SelectItem value={NONE_VALUE}>{noneLabel}</SelectItem>
          {options.map((row) => (
            <SelectItem key={row.code} value={row.code}>
              {row.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

function phoneLabelText(label: string, t: ReturnType<typeof useTranslations>) {
  const code = normalizePhoneLabel(label);
  if (!code) {
    return "";
  }
  return t(`phoneLabel_${code}`);
}

export function MemberClubRecordPanel({
  memberId,
  clubId,
  overviewEmail = "",
  numberLocked = false,
  canMarkVerified = false,
  onVerified,
}: Props) {
  const t = useTranslations("ClubMgmt");
  const verifyT = useTranslations("Verification");
  const common = useTranslations("Common");
  const locale = useLocale();
  const router = useRouter();
  const [record, setRecord] = useState<MemberRecord | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [ssnError, setSsnError] = useState("");
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [checkups, setCheckups] = useState<Array<{ id: number; checked_on: string; notes: string }>>([]);
  const [contacts, setContacts] = useState<MemberContactRow[]>([]);
  const [convertingPersonId, setConvertingPersonId] = useState<number | null>(null);
  const [fees, setFees] = useState<Array<{ id: number; name: string; amount: string }>>([]);
  const [adding, setAdding] = useState<ListKind | null>(null);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  const [savingDraft, setSavingDraft] = useState(false);
  const [emailDraft, setEmailDraft] = useState({ email: "", use_for_invoice: true });
  const [phoneDraft, setPhoneDraft] = useState({ number: "", label: "mobile" });
  const [addressDraft, setAddressDraft] = useState<AddressValue>(emptyAddress());
  const [checkupDraft, setCheckupDraft] = useState({ checked_on: "", notes: "" });
  const [contactDraft, setContactDraft] = useState({
    first_name: "",
    last_name: "",
    relation: "father",
    is_emergency: true,
    email: "",
    phone: "",
    also_family: false,
  });
  const [contactAddress, setContactAddress] = useState<AddressValue>(emptyAddress());
  const [guardianAddresses, setGuardianAddresses] = useState<AddressValue[]>([]);
  const [memberMatches, setMemberMatches] = useState<ContactMemberMatch[]>([]);
  const [differentPerson, setDifferentPerson] = useState(false);
  const [chosenMemberId, setChosenMemberId] = useState<number | null>(null);

  useEffect(() => {
    if (adding !== "contact") {
      return;
    }
    const firstName = contactDraft.first_name.trim();
    const lastName = contactDraft.last_name.trim();
    if (!clubId || firstName.length < 2 || lastName.length < 2) {
      setMemberMatches([]);
      setChosenMemberId(null);
      return;
    }
    const handle = window.setTimeout(() => {
      void findContactMemberMatches(clubId, firstName, lastName, memberId)
        .then((rows) => {
          setMemberMatches(rows);
          setChosenMemberId((current) => (rows.some((row) => row.id === current) ? current : rows.length === 1 ? rows[0].id : null));
        })
        .catch(() => setMemberMatches([]));
    }, 300);
    return () => window.clearTimeout(handle);
  }, [adding, clubId, contactDraft.first_name, contactDraft.last_name, memberId]);

  const load = useCallback(async () => {
    setErrorMessage(null);
    try {
      const [nextRecord, nextCheckups, nextContacts, nextFees] = await Promise.all([
        getMemberRecord(memberId),
        listCheckups(memberId),
        listContacts(memberId),
        listFees(clubId),
      ]);
      setFees(nextFees);
      setRecord({
        ...nextRecord,
        invoice_delivery: nextRecord.invoice_delivery || "email",
        membership_fee: nextRecord.membership_fee ?? null,
        pays_license_fee: nextRecord.pays_license_fee !== false,
        social_security_country: nextRecord.social_security_country || "LU",
        nationality_1: nationalityCodeFromStored(nextRecord.nationality_1),
        nationality_2: nationalityCodeFromStored(nextRecord.nationality_2),
        emails: nextRecord.emails.filter((row) => row.email.trim()),
        phones: nextRecord.phones.filter((row) => row.number.trim()),
        addresses: nextRecord.addresses.filter(
          (row) => row.street.trim() || row.postal_code.trim() || row.locality.trim()
        ),
      });
      setCheckups(nextCheckups);
      setContacts(nextContacts);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("loadError"));
    }
  }, [clubId, memberId, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const persist = async (next: MemberRecord) => {
    const saved = await saveMemberRecord(memberId, {
      ...next,
      nationality_1: nationalityCodeFromStored(next.nationality_1),
      nationality_2: nationalityCodeFromStored(next.nationality_2),
      emails: next.emails.filter((row) => row.email.trim()),
      phones: next.phones.filter((row) => row.number.trim()),
      addresses: next.addresses.filter(
        (row) => row.street.trim() || row.postal_code.trim() || row.locality.trim()
      ),
    });
    const cleaned: MemberRecord = {
      ...saved,
      invoice_delivery: saved.invoice_delivery || "email",
      membership_fee: saved.membership_fee ?? null,
      pays_license_fee: saved.pays_license_fee !== false,
      social_security_country: saved.social_security_country || "LU",
      nationality_1: nationalityCodeFromStored(saved.nationality_1),
      nationality_2: nationalityCodeFromStored(saved.nationality_2),
      emails: saved.emails.filter((row) => row.email.trim()),
      phones: saved.phones.filter((row) => row.number.trim()),
      addresses: saved.addresses.filter(
        (row) => row.street.trim() || row.postal_code.trim() || row.locality.trim()
      ),
    };
    setRecord(cleaned);
    setSuccessMessage(t("saved"));
    return cleaned;
  };

  const chooseInvoiceAddress = async (index: number, checked: boolean) => {
    if (!record) return;
    const previous = record;
    const addresses = markSingleInvoiceAddress(record.addresses, index, checked);
    setRecord({ ...record, addresses });
    setErrorMessage(null);
    try {
      await persist({ ...record, addresses });
    } catch (error) {
      setRecord(previous);
      setErrorMessage(invoiceAddressSaveMessage(error, t("oneInvoiceAddress"), t("saveError")));
    }
  };

  if (!record) {
    return <ActionNotices error={errorMessage} onDismiss={() => setErrorMessage(null)} />;
  }

  const saveIdentity = async () => {
    setErrorMessage(null);
    setSsnError("");
    try {
      await persist(record);
    } catch (error) {
      const field = apiErrorField(error, "social_security_number");
      if (field) {
        setSsnError(ssnFieldLabel(field, t));
        return;
      }
      setErrorMessage(invoiceAddressSaveMessage(error, t("oneInvoiceAddress"), t("saveError")));
    }
  };

  const trimmedOverview = overviewEmail.trim();
  const overviewEmailInUse = record.emails.some(
    (row) => row.email.trim().toLowerCase() === trimmedOverview.toLowerCase()
  );

  const closeDraft = () => {
    setAdding(null);
    setEditingIndex(null);
    setEmailDraft({ email: "", use_for_invoice: record.emails.every((row) => !row.use_for_invoice) });
    setPhoneDraft({ number: "", label: "mobile" });
    setAddressDraft({ ...emptyAddress(), use_for_invoice: record.addresses.every((row) => !row.use_for_invoice) });
    setCheckupDraft({ checked_on: "", notes: "" });
    setContactDraft({ first_name: "", last_name: "", relation: "father", is_emergency: true, email: "", phone: "", also_family: false });
    setContactAddress(emptyAddress());
  };

  const handleReuseOverviewEmail = async () => {
    if (!trimmedOverview) return;
    setErrorMessage(null);
    try {
      const useForInvoice = record.emails.every((row) => !row.use_for_invoice);
      await persist({
        ...record,
        emails: [...record.emails, { id: 0, email: trimmedOverview, use_for_invoice: useForInvoice }],
      });
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    }
  };

  const startAdd = (kind: ListKind) => {
    closeDraft();
    if (kind === "email") {
      setEmailDraft({ email: "", use_for_invoice: record.emails.every((row) => !row.use_for_invoice) });
    }
    if (kind === "phone") {
      setPhoneDraft({ number: "", label: "mobile" });
    }
    if (kind === "address") {
      setAddressDraft({ ...emptyAddress(), use_for_invoice: record.addresses.every((row) => !row.use_for_invoice) });
    }
    if (kind === "checkup") {
      setCheckupDraft({ checked_on: "", notes: "" });
    }
    if (kind === "contact") {
      setContactDraft({
        first_name: "",
        last_name: "",
        relation: "father",
        is_emergency: true,
        email: "",
        phone: "",
        also_family: Boolean(record.family_name),
      });
      setContactAddress({ ...emptyAddress(), use_for_invoice: true });
      setGuardianAddresses([]);
    }
    setAdding(kind);
    setEditingIndex(null);
  };

  const startEditEmail = (index: number) => {
    const row = record.emails[index];
    setAdding("email");
    setEditingIndex(index);
    setEmailDraft({ email: row.email, use_for_invoice: row.use_for_invoice });
  };

  const startEditPhone = (index: number) => {
    const row = record.phones[index];
    setAdding("phone");
    setEditingIndex(index);
    setPhoneDraft({ number: row.number, label: normalizePhoneLabel(row.label) || "mobile" });
  };

  const startEditAddress = (index: number) => {
    const row = record.addresses[index];
    setAdding("address");
    setEditingIndex(index);
    setAddressDraft({
      postal_code: row.postal_code,
      locality: row.locality,
      street: row.street,
      house_number: row.house_number,
      line2: row.line2,
      country: row.country || "LU",
      use_for_invoice: row.use_for_invoice,
    });
  };

  const startEditContact = (index: number) => {
    const row = contacts[index];
    setAdding("contact");
    setEditingIndex(index);
    const email = row.person_detail.emails?.find((item) => item.use_for_invoice)?.email || row.person_detail.emails?.[0]?.email || "";
    const phone = row.person_detail.phones?.[0]?.number || "";
    const storedAddresses = (row.person_detail.addresses || []).map((item) => ({
      street: item.street,
      house_number: item.house_number,
      line2: item.line2,
      postal_code: item.postal_code,
      locality: item.locality,
      country: item.country || "LU",
      use_for_invoice: item.use_for_invoice,
    }));
    setGuardianAddresses(storedAddresses);
    const address = storedAddresses.find((item) => item.use_for_invoice) || storedAddresses[0];
    setContactDraft({
      first_name: row.person_detail.first_name,
      last_name: row.person_detail.last_name,
      relation: row.relation,
      is_emergency: row.is_emergency,
      email,
      phone,
      also_family: false,
    });
    setContactAddress(
      address
        ? {
            street: address.street,
            house_number: address.house_number,
            line2: address.line2,
            postal_code: address.postal_code,
            locality: address.locality,
            country: address.country || "LU",
            use_for_invoice: address.use_for_invoice,
          }
        : { ...emptyAddress(), use_for_invoice: true },
    );
  };

  const saveEmailDraft = async () => {
    if (!emailDraft.email.trim()) {
      setErrorMessage(t("emailRequired"));
      return;
    }
    setSavingDraft(true);
    setErrorMessage(null);
    try {
      const targetIndex = editingIndex;
      const nextRow = {
        id: targetIndex !== null ? record.emails[targetIndex].id : 0,
        email: emailDraft.email.trim(),
        use_for_invoice: emailDraft.use_for_invoice,
      };
      const emails = targetIndex !== null
        ? record.emails.map((row, index) => (index === targetIndex ? nextRow : row))
        : [...record.emails, nextRow];
      await persist({
        ...record,
        emails: emailDraft.use_for_invoice
          ? emails.map((row, index) => ({
              ...row,
              use_for_invoice: targetIndex !== null ? index === targetIndex : index === emails.length - 1,
            }))
          : emails,
      });
      closeDraft();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setSavingDraft(false);
    }
  };

  const savePhoneDraft = async () => {
    if (!phoneDraft.number.trim()) {
      setErrorMessage(t("phoneRequired"));
      return;
    }
    setSavingDraft(true);
    setErrorMessage(null);
    try {
      const targetIndex = editingIndex;
      const nextRow = {
        id: targetIndex !== null ? record.phones[targetIndex].id : 0,
        number: phoneDraft.number.trim(),
        label: normalizePhoneLabel(phoneDraft.label) || "mobile",
      };
      const phones = targetIndex !== null
        ? record.phones.map((row, index) => (index === targetIndex ? nextRow : row))
        : [...record.phones, nextRow];
      await persist({ ...record, phones });
      closeDraft();
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : t("saveError"));
    } finally {
      setSavingDraft(false);
    }
  };

  const saveAddressDraft = async () => {
    if (!addressDraft.street.trim() && !addressDraft.postal_code.trim() && !addressDraft.locality.trim()) {
      setErrorMessage(t("addressRequired"));
      return;
    }
    setSavingDraft(true);
    setErrorMessage(null);
    try {
      const targetIndex = editingIndex;
      const nextRow = {
        id: targetIndex !== null ? record.addresses[targetIndex].id : 0,
        ...addressDraft,
      };
      const addresses = targetIndex !== null
        ? record.addresses.map((row, index) => (index === targetIndex ? nextRow : row))
        : [...record.addresses, nextRow];
      await persist({
        ...record,
        addresses: addressDraft.use_for_invoice
          ? addresses.map((row, index) => ({
              ...row,
              use_for_invoice: targetIndex !== null ? index === targetIndex : index === addresses.length - 1,
            }))
          : addresses,
      });
      closeDraft();
    } catch (error) {
      setErrorMessage(invoiceAddressSaveMessage(error, t("oneInvoiceAddress"), t("saveError")));
    } finally {
      setSavingDraft(false);
    }
  };

  const saveContactDraft = async () => {
    const firstName = formatFirstName(contactDraft.first_name);
    const lastName = formatLastName(contactDraft.last_name);
    if (!firstName || !lastName) {
      setErrorMessage(t("contactRequired"));
      return;
    }
    const parentDetails = record.is_underage || PARENT_RELATIONS.has(contactDraft.relation);
    const severalGuardianAddresses = guardianAddresses.length > 1;
    const detailPayload = parentDetails
      ? {
          email: contactDraft.email.trim(),
          phone: contactDraft.phone.trim(),
          ...(severalGuardianAddresses
            ? {}
            : {
                street: contactAddress.street,
                house_number: contactAddress.house_number,
                line2: contactAddress.line2,
                postal_code: contactAddress.postal_code,
                locality: contactAddress.locality,
                country: contactAddress.country,
                use_for_invoice: contactAddress.use_for_invoice,
              }),
        }
      : {};
    setSavingDraft(true);
    setErrorMessage(null);
    try {
      if (editingIndex !== null) {
        const row = contacts[editingIndex];
        const personPayload: Record<string, unknown> = { first_name: firstName, last_name: lastName };
        if (severalGuardianAddresses) {
          const target = Math.max(
            guardianAddresses.findIndex((item) => item.use_for_invoice),
            0,
          );
          personPayload.addresses = guardianAddresses.map((item, index) =>
            index === target
              ? {
                  street: contactAddress.street,
                  house_number: contactAddress.house_number,
                  line2: contactAddress.line2,
                  postal_code: contactAddress.postal_code,
                  locality: contactAddress.locality,
                  country: contactAddress.country,
                  use_for_invoice: contactAddress.use_for_invoice,
                }
              : { ...item, use_for_invoice: false },
          );
        }
        await updatePerson(row.person, personPayload);
        await updateContact(row.id, {
          relation: contactDraft.relation,
          is_emergency: contactDraft.is_emergency,
          ...detailPayload,
        });
      } else {
        if (memberMatches.length > 1 && !differentPerson && !chosenMemberId) {
          setErrorMessage(t("contactChooseMember"));
          setSavingDraft(false);
          return;
        }
        const linked = await linkContact({
          member: memberId,
          first_name: firstName,
          last_name: lastName,
          relation: contactDraft.relation,
          is_emergency: contactDraft.is_emergency,
          different_person: differentPerson,
          member_id: differentPerson ? undefined : chosenMemberId,
          also_family: parentDetails && contactDraft.also_family,
          ...detailPayload,
        });
        setSuccessMessage(linked.already_member ? t("contactAlreadyMember", { name: linked.linked_member_name }) : t("saved"));
        setDifferentPerson(false);
        closeDraft();
        await load();
        return;
      }
      closeDraft();
      setSuccessMessage(t("saved"));
      await load();
    } catch (error) {
      setErrorMessage(invoiceAddressSaveMessage(error, t("oneInvoiceAddress"), t("saveError")));
    } finally {
      setSavingDraft(false);
    }
  };

  const emailEditor = (
    <div className="space-y-3">
      <div>
        <Label htmlFor="record-email" required>
          {t("emails")}
        </Label>
        <Input
          id="record-email"
          type="email"
          className="mt-1"
          value={emailDraft.email}
          placeholder={t("emails")}
          onChange={(event) => setEmailDraft({ ...emailDraft, email: event.target.value })}
          required
        />
      </div>
      <label className="flex items-center gap-2 text-sm">
        <Checkbox
          checked={emailDraft.use_for_invoice}
          onCheckedChange={(checked) => setEmailDraft({ ...emailDraft, use_for_invoice: Boolean(checked) })}
        />
        {t("useForInvoice")}
      </label>
    </div>
  );

  const phoneEditor = (
    <div className="grid gap-3 md:grid-cols-2">
      <div>
        <Label htmlFor="record-phone" required>
          {t("phone")}
        </Label>
        <Input
          id="record-phone"
          className="mt-1"
          value={phoneDraft.number}
          placeholder={t("phone")}
          onChange={(event) => setPhoneDraft({ ...phoneDraft, number: event.target.value })}
          required
        />
      </div>
      <div>
        <Label>{t("phoneLabel")}</Label>
        <PopoverSelect
          className="mt-1 w-full"
          value={normalizePhoneLabel(phoneDraft.label) || "mobile"}
          onValueChange={(value) => setPhoneDraft({ ...phoneDraft, label: value })}
          ariaLabel={t("phoneLabel")}
          options={PHONE_LABELS.map((label) => ({ value: label, label: t(`phoneLabel_${label}`) }))}
        />
      </div>
    </div>
  );

  const addressEditor = (
    <div className="space-y-3">
      <LuAddressFields value={addressDraft} onChange={setAddressDraft} />
      <InvoiceAddressMark
        checked={addressDraft.use_for_invoice}
        label={t("useForInvoice")}
        hint={t("oneInvoiceAddressHint")}
        hintId="member-address-invoice-hint"
        onCheckedChange={(checked) => setAddressDraft({ ...addressDraft, use_for_invoice: checked })}
      />
    </div>
  );

  const contactEditor = (
    <div className="space-y-3">
      <div className="grid gap-2 md:grid-cols-2">
        <div>
          <div className="md:flex md:min-h-[var(--control-height)] md:items-center">
          <Label htmlFor="contact-last-name" required>
            {t("lastName")}
          </Label>
          </div>
          <Input
            id="contact-last-name"
            className="mt-1 w-full md:mt-2"
            placeholder={t("lastName")}
            value={contactDraft.last_name}
            onChange={(event) =>
              setContactDraft({ ...contactDraft, last_name: event.target.value.toLocaleUpperCase("fr-LU") })
            }
            onBlur={() =>
              setContactDraft((current) => ({ ...current, last_name: formatLastName(current.last_name) }))
            }
            required
          />
        </div>
        <div>
          <div className="md:flex md:min-h-[var(--control-height)] md:items-center">
          <Label htmlFor="contact-first-name" required>
            {t("firstName")}
          </Label>
          </div>
          <Input
            id="contact-first-name"
            className="mt-1 w-full md:mt-2"
            placeholder={t("firstName")}
            value={contactDraft.first_name}
            onChange={(event) => setContactDraft({ ...contactDraft, first_name: event.target.value })}
            onBlur={() =>
              setContactDraft((current) => ({ ...current, first_name: formatFirstName(current.first_name) }))
            }
            required
          />
        </div>
        <div>
          <div className="md:flex md:min-h-[var(--control-height)] md:items-center">
          <Label>{t("relationLabel")}</Label>
          </div>
          <PopoverSelect
            className="mt-1 w-full md:mt-2"
            value={contactDraft.relation}
            onValueChange={(value) => setContactDraft({ ...contactDraft, relation: value })}
            ariaLabel={t("relationLabel")}
            options={RELATIONS.map((rel) => ({ value: rel, label: t(`relation_${rel}`) }))}
          />
        </div>
        <label className="flex items-center gap-2 text-sm md:mt-[calc(var(--control-height)+0.5rem)] md:min-h-[var(--control-height)]">
          <Checkbox
            checked={contactDraft.is_emergency}
            onCheckedChange={(checked) => setContactDraft({ ...contactDraft, is_emergency: Boolean(checked) })}
          />
          {t("emergency")}
        </label>
      </div>
      {record.is_underage || PARENT_RELATIONS.has(contactDraft.relation) ? (
        <div className="space-y-3">
          <div className="grid gap-2 md:grid-cols-2">
            <Input
              type="email"
              placeholder={t("parentEmail")}
              value={contactDraft.email}
              onChange={(event) => setContactDraft({ ...contactDraft, email: event.target.value })}
            />
            <Input
              placeholder={t("phone")}
              value={contactDraft.phone}
              onChange={(event) => setContactDraft({ ...contactDraft, phone: event.target.value })}
            />
          </div>
          {guardianAddresses.length > 1 ? (
            <InvoiceAddressChoices
              rows={guardianAddresses}
              hint={t("oneInvoiceAddressHint")}
              hintId="guardian-address-invoice-hint"
              labelFor={(row) => <PostalAddressBlock address={row} locale={locale} />}
              ariaFor={(row) => postalAddressLines(row, locale).join(", ") || t("addresses")}
              onChange={(next) => {
                setGuardianAddresses(next);
                const chosen = next.find((row) => row.use_for_invoice);
                if (chosen) {
                  setContactAddress(chosen);
                } else {
                  setContactAddress((current) => ({ ...current, use_for_invoice: false }));
                }
              }}
            />
          ) : (
            <InvoiceAddressMark
              checked={contactAddress.use_for_invoice}
              label={t("useForInvoice")}
              hint={t("oneInvoiceAddressHint")}
              hintId="guardian-address-invoice-hint"
              onCheckedChange={(checked) => setContactAddress({ ...contactAddress, use_for_invoice: checked })}
            />
          )}
          <LuAddressFields value={contactAddress} onChange={setContactAddress} />
          {record.family_name && editingIndex === null ? (
            <label className="flex items-center gap-2 text-sm">
              <Checkbox
                checked={contactDraft.also_family}
                onCheckedChange={(checked) => setContactDraft({ ...contactDraft, also_family: Boolean(checked) })}
              />
              {t("alsoForFamily", { name: record.family_name })}
            </label>
          ) : null}
        </div>
      ) : null}
      {memberMatches.length > 0 && !differentPerson ? (
        <div className="rounded-[var(--radius-form)] border border-border bg-secondary/50 p-3 text-sm">
          <p className="font-medium text-foreground">{t("contactMatchesTitle")}</p>
          <div className="mt-2 space-y-2">
            {memberMatches.map((match) => (
              <label key={match.id} className="flex items-center gap-2">
                {memberMatches.length > 1 ? (
                  <input
                    type="radio"
                    name="contact-member-match"
                    checked={chosenMemberId === match.id}
                    onChange={() => setChosenMemberId(match.id)}
                  />
                ) : null}
                <span>
                  {match.name}
                  {match.ltf_licenseid ? ` · ${match.ltf_licenseid}` : ""}
                </span>
              </label>
            ))}
          </div>
        </div>
      ) : null}
      {memberMatches.length > 0 ? (
        <label className="flex items-center gap-2 text-sm">
          <Checkbox checked={differentPerson} onCheckedChange={(checked) => setDifferentPerson(Boolean(checked))} />
          {t("contactDifferentPerson")}
        </label>
      ) : null}
    </div>
  );

  return (
    <div className="space-y-3">
      <ActionNotices
        error={errorMessage}
        success={successMessage}
        onDismiss={() => {
          setErrorMessage(null);
          setSuccessMessage(null);
        }}
      />
      <FormPanel>
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <h2 className="text-section text-foreground">{t("recordTitle")}</h2>
          {record.is_underage ? <StatusBadge label={t("underage")} tone="warning" /> : null}
          {record.last_checkup_on ? (
            <StatusBadge label={t("lastCheckup", { date: formatDisplayDate(record.last_checkup_on) })} tone="success" />
          ) : (
            <StatusBadge label={t("noCheckup")} tone="neutral" />
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-2">
            <div className="flex min-h-[var(--control-height)] items-center gap-2">
              <Label className="w-auto">{verifyT("ssnCountry")}</Label>
              <FieldLock locked={numberLocked} lockedLabel={verifyT("fieldLocked")} openLabel={verifyT("fieldOpen")} />
            </div>
            <PopoverSelect
              ariaLabel={verifyT("ssnCountry")}
              className="w-full"
              disabled={numberLocked}
              value={record.social_security_country || "LU"}
              onValueChange={(value) =>
                setRecord({
                  ...record,
                  social_security_country: value,
                  social_security_number: isMaskedSecretNumber(record.social_security_number)
                    ? record.social_security_number
                    : sanitizeStoredNumber(value, record.social_security_number),
                })
              }
              options={[
                { value: "LU", label: verifyT("countryLU") },
                { value: "DE", label: verifyT("countryDE") },
                { value: "FR", label: verifyT("countryFR") },
                { value: "BE", label: verifyT("countryBE") },
              ]}
            />
            {numberLocked ? <p className="text-xs text-muted">{verifyT("lockedHint")}</p> : null}
          </div>
          <SecretNumberField
            key={`record-${memberId}`}
            id={`member-record-ssn-${memberId}`}
            label={t("ssn")}
            locked={numberLocked}
            canReveal
            lockedLabel={verifyT("fieldLocked")}
            openLabel={verifyT("fieldOpen")}
            showLabel={verifyT("showNumber")}
            hideLabel={verifyT("hideNumber")}
            memberId={memberId}
            maxLength={(record.social_security_country || "LU") === "FR" ? 15 : (record.social_security_country || "LU") === "DE" ? 12 : (record.social_security_country || "LU") === "BE" ? 11 : 13}
            value={record.social_security_number}
            error={ssnError}
            onChange={(next) => {
              setSsnError("");
              setRecord({
                ...record,
                social_security_number: sanitizeStoredNumber(record.social_security_country || "LU", next),
              });
            }}
          />
          <div className="space-y-2">
            <div className="flex min-h-[var(--control-height)] items-center">
              <Label htmlFor={`record-joined-${memberId}`} className="w-auto">{t("joinedAt")}</Label>
            </div>
            <Input
              id={`record-joined-${memberId}`}
              type="date"
              className="w-full"
              value={record.joined_at || ""}
              onChange={(event) => setRecord({ ...record, joined_at: event.target.value })}
            />
          </div>
          <NationalityField
            label={t("nationality1")}
            value={record.nationality_1}
            noneLabel={t("nationalityNone")}
            locale={locale}
            onChange={(next) => setRecord({ ...record, nationality_1: next })}
          />
          <NationalityField
            label={t("nationality2")}
            value={record.nationality_2}
            noneLabel={t("nationalityNone")}
            locale={locale}
            onChange={(next) => setRecord({ ...record, nationality_2: next })}
          />
          <div className="space-y-2 sm:col-span-2">
            <label className="flex min-h-[var(--control-height)] items-center gap-2 text-foreground">
              <Checkbox
                checked={record.pays_license_fee !== false}
                onCheckedChange={(value) => setRecord({ ...record, pays_license_fee: value === true })}
              />
              <span className="text-sm font-medium">{t("paysLicenseFee")}</span>
            </label>
            <p className="text-xs text-muted">{t("paysLicenseFeeHint")}</p>
          </div>
          {fees.length > 0 ? (
            <div className="space-y-2 sm:col-span-2">
              <div className="flex min-h-[var(--control-height)] items-center">
                <Label htmlFor={`record-fee-${memberId}`} className="w-auto">{t("memberFeeLabel")}</Label>
              </div>
              <Select
                value={record.membership_fee ? String(record.membership_fee) : "default"}
                onValueChange={(value) =>
                  setRecord({ ...record, membership_fee: value === "default" ? null : Number(value) })
                }
                modal={false}
              >
                <SelectTrigger id={`record-fee-${memberId}`} className="w-full"><SelectValue placeholder={t("memberFeeLabel")} /></SelectTrigger>
                <SelectContent position="popper">
                  <SelectItem value="default">{t("memberFeeDefault")}</SelectItem>
                  {fees.map((fee) => (
                    <SelectItem key={fee.id} value={String(fee.id)}>
                      {fee.name} · {fee.amount} EUR
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <p className="text-xs text-muted">{t("memberFeeHint")}</p>
            </div>
          ) : null}
          <div className="space-y-2 sm:col-span-2">
            <div className="flex min-h-[var(--control-height)] items-center">
              <Label htmlFor={`record-notes-${memberId}`} className="w-auto">{t("medicalNotes")}</Label>
            </div>
            <textarea
              id={`record-notes-${memberId}`}
              className="min-h-24 w-full rounded-[var(--radius-form)] border border-[var(--border)] bg-[var(--field-background)] px-3 py-2 text-sm text-[var(--field-foreground)]"
              value={record.medical_notes}
              onChange={(event) => setRecord({ ...record, medical_notes: event.target.value })}
            />
          </div>
        </div>
      </FormPanel>

      <FormPanel>
        <h3 className="text-section text-foreground">{t("deliveryLabel")}</h3>
        <p className="mt-1 text-sm text-muted">{t("deliveryHint")}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {(["email", "post", "hand"] as const).map((option) => {
            const Icon = option === "email" ? Mail : option === "post" ? Send : Hand;
            const label = option === "email" ? t("deliveryEmail") : option === "post" ? t("deliveryPost") : t("deliveryHand");
            return (
              <Button
                key={option}
                type="button"
                variant={shownDelivery(record.invoice_delivery) === option ? "primary" : "outline"}
                onClick={() => setRecord({ ...record, invoice_delivery: option })}
              >
                <Icon aria-hidden />
                {label}
              </Button>
            );
          })}
        </div>
        <DeliveryNote record={record} />
      </FormPanel>

      <FormPanel>
        <h3 className="text-section text-foreground">{t("emails")}</h3>
        {record.emails.length === 0 && adding !== "email" ? (
          <p className="mt-2 text-sm text-muted">{t("noEmailsYet")}</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {record.emails.map((row, index) => (
              <li key={`${row.id}-${row.email}`} className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-form)] border border-border px-3 py-2 text-sm">
                <span>
                  {row.email}
                  {row.use_for_invoice ? <span className="ml-2 text-xs text-muted">{t("useForInvoice")}</span> : null}
                </span>
                <RowActionMenu
                  label={common("rowActionsLabel")}
                  actions={[
                    { key: "edit",
                        icon: <Pencil aria-hidden />, label: t("editItem"), onSelect: () => startEditEmail(index) },
                    {
                      key: "delete",
                        icon: <Trash2 aria-hidden />,
                      label: t("removeItem"),
                      destructive: true,
                      onSelect: () => {
                        setErrorMessage(null);
                        void persist({ ...record, emails: record.emails.filter((_, i) => i !== index) }).catch((error) => {
                          setErrorMessage(error instanceof Error ? error.message : t("saveError"));
                        });
                      },
                    },
                  ]}
                />
              </li>
            ))}
          </ul>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
            {trimmedOverview && !overviewEmailInUse ? (
              <Button type="button" variant="outline" onClick={() => void handleReuseOverviewEmail()}>
                {t("reuseOverviewEmail", { email: trimmedOverview })}
              </Button>
            ) : null}
            <Button type="button" variant="outline" onClick={() => startAdd("email")}>
              {t("addEmail")}
            </Button>
          </div>
      </FormPanel>

      <FormPanel>
        <h3 className="text-section text-foreground">{t("phones")}</h3>
        {record.phones.length === 0 && adding !== "phone" ? (
          <p className="mt-2 text-sm text-muted">{t("noPhonesYet")}</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {record.phones.map((row, index) => (
              <li key={`${row.id}-${row.number}`} className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-form)] border border-border px-3 py-2 text-sm">
                <span>
                  {row.number}
                  {phoneLabelText(row.label, t) ? ` · ${phoneLabelText(row.label, t)}` : ""}
                </span>
                <RowActionMenu
                  label={common("rowActionsLabel")}
                  actions={[
                    { key: "edit",
                        icon: <Pencil aria-hidden />, label: t("editItem"), onSelect: () => startEditPhone(index) },
                    {
                      key: "delete",
                        icon: <Trash2 aria-hidden />,
                      label: t("removeItem"),
                      destructive: true,
                      onSelect: () => {
                        setErrorMessage(null);
                        void persist({ ...record, phones: record.phones.filter((_, i) => i !== index) }).catch((error) => {
                          setErrorMessage(error instanceof Error ? error.message : t("saveError"));
                        });
                      },
                    },
                  ]}
                />
              </li>
            ))}
          </ul>
        )}
        <Button className="mt-3" type="button" variant="outline" onClick={() => startAdd("phone")}>
          {t("addPhone")}
        </Button>
      </FormPanel>

      <FormPanel>
        <h3 className="text-section text-foreground">{t("addresses")}</h3>
        <p className="mt-1 text-sm text-muted">{t("oneInvoiceAddressHint")}</p>
        {record.addresses.length === 0 && adding !== "address" ? (
          <p className="mt-2 text-sm text-muted">{t("noAddressesYet")}</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {record.addresses.map((row, index) => (
              <li key={`${row.id}-${row.postal_code}-${row.street}`} className="flex flex-wrap items-start justify-between gap-3 rounded-[var(--radius-form)] border border-border px-3 py-2 text-sm">
                <div className="min-w-0 flex-1 space-y-2">
                  <PostalAddressBlock address={row} locale={locale} />
                  <InvoiceAddressMark
                    checked={row.use_for_invoice}
                    label={t("useForInvoice")}
                    ariaLabel={`${t("useForInvoice")}: ${postalAddressLines(row, locale).join(", ")}`}
                    onCheckedChange={(checked) => void chooseInvoiceAddress(index, checked)}
                  />
                </div>
                <RowActionMenu
                  label={common("rowActionsLabel")}
                  actions={[
                    { key: "edit",
                        icon: <Pencil aria-hidden />, label: t("editItem"), onSelect: () => startEditAddress(index) },
                    {
                      key: "delete",
                        icon: <Trash2 aria-hidden />,
                      label: t("removeItem"),
                      destructive: true,
                      onSelect: () => {
                        setErrorMessage(null);
                        void persist({ ...record, addresses: record.addresses.filter((_, i) => i !== index) }).catch((error) => {
                          setErrorMessage(error instanceof Error ? error.message : t("saveError"));
                        });
                      },
                    },
                  ]}
                />
              </li>
            ))}
          </ul>
        )}
        <Button className="mt-3" type="button" variant="outline" onClick={() => startAdd("address")}>
          {t("addAddress")}
        </Button>
      </FormPanel>

      <FormPanel>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-section text-foreground">{t("mediaConsent")}</h3>
            <MediaConsentBadge
              social={Boolean(record.publish_facebook && record.publish_instagram && record.publish_x && record.publish_tiktok)}
              web={Boolean(record.publish_webpage)}
              print={Boolean(record.publish_print)}
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                setRecord({
                  ...record,
                  publish_facebook: true,
                  publish_instagram: true,
                  publish_x: true,
                  publish_tiktok: true,
                  publish_webpage: true,
                  publish_print: true,
                })
              }
            >
              {t("selectAll")}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() =>
                setRecord({
                  ...record,
                  publish_facebook: false,
                  publish_instagram: false,
                  publish_x: false,
                  publish_tiktok: false,
                  publish_webpage: false,
                  publish_print: false,
                })
              }
            >
              {t("clearSelection")}
            </Button>
          </div>
        </div>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {(
            [
              ["social", t("mediaSocial")],
              ["web", t("webpage")],
              ["print", t("printMedia")],
            ] as const
          ).map(([kind, label]) => (
            <label key={kind} className="flex items-center gap-2 text-sm">
              <Checkbox
                checked={
                  kind === "social"
                    ? Boolean(record.publish_facebook && record.publish_instagram && record.publish_x && record.publish_tiktok)
                    : kind === "web"
                      ? Boolean(record.publish_webpage)
                      : Boolean(record.publish_print)
                }
                onCheckedChange={(checked) => {
                  const on = Boolean(checked);
                  if (kind === "social") {
                    setRecord({
                      ...record,
                      publish_facebook: on,
                      publish_instagram: on,
                      publish_x: on,
                      publish_tiktok: on,
                    });
                    return;
                  }
                  if (kind === "web") {
                    setRecord({ ...record, publish_webpage: on });
                    return;
                  }
                  setRecord({ ...record, publish_print: on });
                }}
              />
              {label}
            </label>
          ))}
        </div>
      </FormPanel>

      <FormPanel>
        <h3 className="text-section text-foreground">{t("checkups")}</h3>
        {checkups.length === 0 && adding !== "checkup" ? (
          <p className="mt-2 text-sm text-muted">{t("noCheckupsYet")}</p>
        ) : (
          <ul className="mt-2 space-y-1 text-sm">
            {checkups.map((row) => (
              <li key={row.id}>{row.checked_on}{row.notes ? ` — ${row.notes}` : ""}</li>
            ))}
          </ul>
        )}
        {adding === "checkup" ? (
          <div className="mt-3 space-y-3">
            <Input type="date" autoFocus value={checkupDraft.checked_on} onChange={(event) => setCheckupDraft({ ...checkupDraft, checked_on: event.target.value })} />
            <Input value={checkupDraft.notes} placeholder={t("medicalNotes")} onChange={(event) => setCheckupDraft({ ...checkupDraft, notes: event.target.value })} />
            <DraftActions
              saving={savingDraft}
              saveLabel={savingDraft ? t("saving") : t("saveItem")}
              cancelLabel={t("cancel")}
              onCancel={closeDraft}
              onSave={async () => {
                if (!checkupDraft.checked_on) {
                  setErrorMessage(t("checkupRequired"));
                  return;
                }
                setSavingDraft(true);
                setErrorMessage(null);
                try {
                  await createCheckup({
                    member: memberId,
                    checked_on: checkupDraft.checked_on,
                    notes: checkupDraft.notes.trim() || undefined,
                  });
                  closeDraft();
                  setSuccessMessage(t("saved"));
                  await load();
                } catch (error) {
                  setErrorMessage(error instanceof Error ? error.message : t("saveError"));
                } finally {
                  setSavingDraft(false);
                }
              }}
            />
          </div>
        ) : (
          <Button className="mt-3" type="button" variant="outline" onClick={() => startAdd("checkup")}>
            {t("addCheckup")}
          </Button>
        )}
      </FormPanel>

      <FormPanel>
        <h3 className="text-section text-foreground">{t("contacts")}</h3>
        {contacts.length === 0 && adding !== "contact" ? (
          <p className="mt-2 text-sm text-muted">{t("noContactsYet")}</p>
        ) : (
          <ul className="mt-2 space-y-2 text-sm">
            {contacts.map((row, index) => (
              <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 rounded-[var(--radius-form)] border border-border px-3 py-2">
                <span>
                  {formatFullName(row.person_detail)} ({t(`relation_${row.relation}`)})
                  {row.is_primary ? ` · ${t("primaryContact")}` : ""}
                  {row.is_emergency ? ` · ${t("emergency")}` : ""}
                </span>
                <RowActionMenu
                  label={common("rowActionsLabel")}
                  actions={[
                    { key: "edit",
                        icon: <Pencil aria-hidden />, label: t("editItem"), onSelect: () => startEditContact(index) },
                    row.person_detail.converted_member
                      ? {
                          key: "open",
                        icon: <ExternalLink aria-hidden />,
                          label: t("openMember"),
                          onSelect: () => router.push(`/${locale}/dashboard/club/members/${row.person_detail.converted_member}`),
                        }
                      : {
                          key: "member",
                        icon: <User aria-hidden />,
                          label: t("makeMember"),
                          disabled: convertingPersonId === row.person,
                          onSelect: () => {
                            setConvertingPersonId(row.person);
                            setErrorMessage(null);
                            void convertPersonToMember(row.person)
                              .then((converted) => {
                                router.push(`/${locale}/dashboard/club/members/${converted.member_id}`);
                              })
                              .catch((error) => {
                                setErrorMessage(error instanceof Error ? error.message : t("saveError"));
                                setConvertingPersonId(null);
                              });
                          },
                        },
                  ]}
                />
              </li>
            ))}
          </ul>
        )}
        <Button className="mt-3" type="button" variant="outline" onClick={() => startAdd("contact")}>
          {t("addContact")}
        </Button>
      </FormPanel>
      <SidePanel
        open={adding === "email"}
        title={editingIndex !== null ? t("editItem") : t("addEmail")}
        closeLabel={t("cancel")}
        onClose={closeDraft}
        footer={
          <>
            <Button type="button" variant="primary" onClick={() => void saveEmailDraft()} disabled={savingDraft}>
              {savingDraft ? t("saving") : t("saveItem")}
            </Button>
          </>
        }
      >
        {emailEditor}
      </SidePanel>
      <SidePanel
        open={adding === "phone"}
        title={editingIndex !== null ? t("editItem") : t("addPhone")}
        closeLabel={t("cancel")}
        onClose={closeDraft}
        footer={
          <>
            <Button type="button" variant="primary" onClick={() => void savePhoneDraft()} disabled={savingDraft}>
              {savingDraft ? t("saving") : t("saveItem")}
            </Button>
          </>
        }
      >
        {phoneEditor}
      </SidePanel>
      <SidePanel
        open={adding === "address"}
        wide
        title={editingIndex !== null ? t("editItem") : t("addAddress")}
        closeLabel={t("cancel")}
        onClose={closeDraft}
        footer={
          <>
            <Button type="button" variant="primary" onClick={() => void saveAddressDraft()} disabled={savingDraft}>
              {savingDraft ? t("saving") : t("saveItem")}
            </Button>
          </>
        }
      >
        {addressEditor}
      </SidePanel>
      <SidePanel
        open={adding === "contact"}
        wide
        title={editingIndex !== null ? t("editItem") : t("addContact")}
        closeLabel={t("cancel")}
        onClose={closeDraft}
        footer={
          <>
            <Button type="button" variant="primary" onClick={() => void saveContactDraft()} disabled={savingDraft}>
              {savingDraft ? t("saving") : t("saveItem")}
            </Button>
          </>
        }
      >
        {contactEditor}
      </SidePanel>

      <ManualVerifyControl memberId={memberId} canMark={canMarkVerified} onVerified={onVerified} />
      <Button type="button" variant="primary" onClick={() => void saveIdentity()}>
        {t("saveRecord")}
      </Button>
    </div>
  );
}
