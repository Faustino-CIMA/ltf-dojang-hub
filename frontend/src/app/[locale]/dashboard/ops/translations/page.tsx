import { redirect } from "next/navigation";

type PageProps = { params: Promise<{ locale: string }> };

export default async function OpsTranslationsRedirect({ params }: PageProps) {
  const { locale } = await params;
  redirect(`/${locale}/dashboard/ops/settings?tab=translations`);
}
