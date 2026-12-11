import { redirect } from "next/navigation";

type PageProps = { params: Promise<{ locale: string }> };

export default async function OpsModulesRedirect({ params }: PageProps) {
  const { locale } = await params;
  redirect(`/${locale}/dashboard/ops/settings?tab=modules`);
}
