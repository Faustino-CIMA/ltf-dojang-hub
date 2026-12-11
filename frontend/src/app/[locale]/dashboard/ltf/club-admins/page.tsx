import { redirect } from "next/navigation";

type PageProps = { params: Promise<{ locale: string }> };

export default async function LtfClubAdminsRedirect({ params }: PageProps) {
  const { locale } = await params;
  redirect(`/${locale}/dashboard/ltf/settings?tab=club-admins`);
}
