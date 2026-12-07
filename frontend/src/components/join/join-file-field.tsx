"use client";

import { Upload, X } from "lucide-react";
import { useRef } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";

export function JoinFileField({
  id,
  accept,
  file,
  onChange,
}: {
  id: string;
  accept: string;
  file: File | null;
  onChange: (file: File | null) => void;
}) {
  const t = useTranslations("Join");
  const inputRef = useRef<HTMLInputElement>(null);

  function pick(next: File | null) {
    onChange(next);
    if (!next && inputRef.current) inputRef.current.value = "";
  }

  return (
    <div className="space-y-2">
      <input
        ref={inputRef}
        id={id}
        type="file"
        accept={accept}
        className="sr-only"
        onChange={(event) => pick(event.target.files?.[0] ?? null)}
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="outline" onClick={() => inputRef.current?.click()}>
          <Upload aria-hidden />
          {file ? t("joinReplaceFile") : t("joinChooseFile")}
        </Button>
        {file ? (
          <Button type="button" variant="outline" onClick={() => pick(null)}>
            <X aria-hidden />
            {t("joinRemoveFile")}
          </Button>
        ) : null}
      </div>
      <p className="min-w-0 truncate text-sm text-muted">{file ? file.name : t("joinNoFile")}</p>
    </div>
  );
}
