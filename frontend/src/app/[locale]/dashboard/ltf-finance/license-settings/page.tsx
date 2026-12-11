import { redirect } from "next/navigation";

type PageProps = {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
};

export default async function LtfFinanceLicenseSettingsRedirect({ params, searchParams }: PageProps) {
  const { locale } = await params;
  const query = await searchParams;
  const next = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (typeof value === "string") {
      next.set(key, value);
    } else if (Array.isArray(value)) {
      value.forEach((item) => next.append(key, item));
    }
  }
  const suffix = next.toString();
  redirect(`/${locale}/dashboard/ltf-finance/settings${suffix ? `?${suffix}` : ""}`);
}
