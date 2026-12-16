"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { FormPanel } from "@/components/ui/list-page-chrome";
import { Switch } from "@/components/ui/switch";
import { getFederationProfile, updateFederationProfile } from "@/lib/ltf-admin-api";
import { paymentChannelsOn, type PaymentChannels } from "@/lib/payment-channels";

const KEYS = ["bank_transfer", "wero", "payconiq", "card"] as const;

export function PaymentChannelSwitches({
  channels,
  iban,
  onChange,
}: {
  channels: PaymentChannels;
  iban?: string;
  onChange: (key: keyof PaymentChannels, next: boolean) => void;
}) {
  const t = useTranslations("Common");
  const labels: Record<(typeof KEYS)[number], string> = {
    bank_transfer: t("paymentChannelBank"),
    wero: t("paymentChannelWero"),
    payconiq: t("paymentChannelPayconiq"),
    card: t("paymentChannelCard"),
  };
  return (
    <div className="space-y-2 md:col-span-2">
      <h3 className="text-sm font-medium text-foreground">{t("paymentChannelsTitle")}</h3>
      <p className="text-xs text-muted">{t("paymentChannelsHint")}</p>
      {KEYS.map((key) => (
        <div key={key} className="space-y-2">
          <Switch
            id={`payment-channel-${key}`}
            checked={channels[key]}
            onCheckedChange={(next) => onChange(key, next)}
            label={labels[key]}
          />
          {key === "bank_transfer" && iban ? <p className="text-sm text-muted">IBAN {iban}</p> : null}
        </div>
      ))}
    </div>
  );
}

export function FederationPaymentChannelsCard() {
  const t = useTranslations("Common");
  const [channels, setChannels] = useState<PaymentChannels>(paymentChannelsOn);
  const [iban, setIban] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getFederationProfile()
      .then((profile) => {
        if (cancelled) return;
        setIban(profile.iban || "");
        setChannels({
          bank_transfer: profile.channel_bank_transfer !== false,
          wero: profile.channel_wero !== false,
          payconiq: profile.channel_payconiq !== false,
          card: profile.channel_card !== false,
        });
      })
      .catch((error: unknown) => {
        if (!cancelled) setErrorMessage(error instanceof Error ? error.message : t("paymentChannelsSaveError"));
      });
    return () => {
      cancelled = true;
    };
  }, [t]);

  async function change(key: keyof PaymentChannels, next: boolean) {
    const previous = channels;
    const updated = { ...channels, [key]: next };
    setChannels(updated);
    setErrorMessage(null);
    try {
      await updateFederationProfile({
        channel_bank_transfer: updated.bank_transfer,
        channel_wero: updated.wero,
        channel_payconiq: updated.payconiq,
        channel_card: updated.card,
      });
    } catch (error) {
      setChannels(previous);
      setErrorMessage(error instanceof Error ? error.message : t("paymentChannelsSaveError"));
    }
  }

  return (
    <FormPanel>
      <PaymentChannelSwitches channels={channels} iban={iban} onChange={(key, next) => void change(key, next)} />
      {errorMessage ? <p className="text-sm text-destructive">{errorMessage}</p> : null}
    </FormPanel>
  );
}
