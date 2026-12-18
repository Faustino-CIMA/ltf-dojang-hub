"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";

import { API_URL } from "@/lib/api";

export function mailTokenPath(token: string): string {
  let raw = token;
  try {
    raw = decodeURIComponent(token);
  } catch {
    raw = token;
  }
  return encodeURIComponent(raw);
}

export default function MailWebViewPage() {
  const params = useParams();
  const token = typeof params?.token === "string" ? params.token : "";
  const locale = typeof params?.locale === "string" ? params.locale : "en";
  const [html, setHtml] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) {
      return;
    }
    let cancelled = false;
    const address = `${API_URL}/api/mail/${mailTokenPath(token)}/?lang=${encodeURIComponent(locale)}`;
    fetch(address)
      .then((response) => response.json())
      .then((body: { ok?: boolean; html?: string; message?: string }) => {
        if (cancelled) {
          return;
        }
        if (body.ok && body.html) {
          setHtml(body.html);
          setMessage("");
          return;
        }
        setHtml("");
        setMessage(body.message || "");
      })
      .catch(() => {
        if (!cancelled) {
          setHtml("");
          setMessage("");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token, locale]);

  return (
    <main className="min-h-screen bg-background">
      {html ? (
        <iframe title="Email" srcDoc={html} className="h-screen w-full border-0 bg-background" />
      ) : (
        <p className="mx-auto max-w-xl px-4 py-16 text-center text-sm text-foreground">{message}</p>
      )}
    </main>
  );
}
