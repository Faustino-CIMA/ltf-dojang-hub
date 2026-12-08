"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";

import { SecretNumberField } from "@/components/members/secret-number-field";
import { isMaskedSecretNumber } from "@/lib/mask-secret";

export function SubsidyYouthNumber({
  memberId,
  value,
  onCommit,
}: {
  memberId: number;
  value: string;
  onCommit: (next: string) => void;
}) {
  const t = useTranslations("ClubAdmin");
  const verifyT = useTranslations("Verification");
  const [current, setCurrent] = useState(value);
  const latest = useRef(value);
  const dirty = useRef(false);

  useEffect(() => {
    latest.current = value;
    setCurrent(value);
    dirty.current = false;
  }, [memberId, value]);

  return (
    <SecretNumberField
      id={`subsidy-ssn-${memberId}`}
      memberId={memberId}
      label={t("subsidiesNationalId")}
      value={current}
      locked={false}
      canReveal
      lockedLabel={verifyT("fieldLocked")}
      openLabel={verifyT("fieldOpen")}
      showLabel={verifyT("showNumber")}
      hideLabel={verifyT("hideNumber")}
      maxLength={13}
      onChange={(next) => {
        latest.current = next;
        setCurrent(next);
      }}
      onUserInput={() => {
        dirty.current = true;
      }}
      onBlur={() => {
        const next = latest.current.trim();
        if (!dirty.current || isMaskedSecretNumber(next)) {
          return;
        }
        dirty.current = false;
        onCommit(next);
      }}
    />
  );
}
