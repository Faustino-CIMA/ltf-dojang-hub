"use client";

import { useParams } from "next/navigation";

import { PhoneSignPage } from "@/components/join/phone-sign-page";

export default function JoinSignPage() {
  const params = useParams();
  const handoff = typeof params?.handoff === "string" ? params.handoff : "";
  return (
    <main className="mx-auto w-full min-w-0 max-w-lg overflow-x-hidden px-4 py-6">
      <PhoneSignPage token={handoff} />
    </main>
  );
}
