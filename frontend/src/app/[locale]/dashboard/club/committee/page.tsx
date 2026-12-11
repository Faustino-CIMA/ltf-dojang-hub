import { redirect } from "next/navigation";

type PageProps = { params: Promise<{ locale: string }> };

export default async function ClubCommitteeRedirect({ params }: PageProps) {
  const { locale } = await params;
  redirect(`/${locale}/dashboard/club/settings?tab=committee`);
}
