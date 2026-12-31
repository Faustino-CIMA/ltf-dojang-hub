"use client";

import { Upload, X } from "lucide-react";
import { useRef } from "react";

import { Button } from "@/components/ui/button";

export function FilePicker({
  id,
  accept,
  file,
  storedName,
  chooseLabel,
  replaceLabel,
  removeLabel,
  emptyLabel,
  onChange,
}: {
  id: string;
  accept: string;
  file: File | null;
  storedName?: string;
  chooseLabel: string;
  replaceLabel: string;
  removeLabel: string;
  emptyLabel: string;
  onChange: (file: File | null) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const shownName = file?.name || storedName || "";

  function pick(next: File | null) {
    onChange(next);
    if (!next && inputRef.current) {
      inputRef.current.value = "";
    }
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
          {shownName ? replaceLabel : chooseLabel}
        </Button>
        {file ? (
          <Button type="button" variant="outline" onClick={() => pick(null)}>
            <X aria-hidden />
            {removeLabel}
          </Button>
        ) : null}
      </div>
      <p className="min-w-0 truncate text-sm text-muted">{shownName || emptyLabel}</p>
    </div>
  );
}
