"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";

import { SecretNumberField } from "@/components/members/secret-number-field";

export function OwnSocialSecurity({ memberId, value }: { memberId: number; value: string }) {
  const t = useTranslations("Member");
  const verifyT = useTranslations("Verification");
  const [current, setCurrent] = useState(value);

  useEffect(() => {
    setCurrent(value);
  }, [memberId, value]);

  if (!value.trim()) {
    return null;
  }
  return (
    <SecretNumberField
      id="own-social-security-number"
      memberId={memberId}
      label={t("ssn")}
      value={current}
      onChange={setCurrent}
      locked
      canReveal
      lockedLabel={verifyT("fieldLocked")}
      openLabel={verifyT("fieldOpen")}
      showLabel={verifyT("showNumber")}
      hideLabel={verifyT("hideNumber")}
    />
  );
}
