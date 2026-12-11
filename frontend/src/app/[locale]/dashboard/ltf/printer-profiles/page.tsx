import { redirect } from "next/navigation";

type PageProps = { params: Promise<{ locale: string }> };

export default async function LtfPrinterProfilesRedirect({ params }: PageProps) {
  const { locale } = await params;
  redirect(`/${locale}/dashboard/ltf/settings?tab=printers`);
}
