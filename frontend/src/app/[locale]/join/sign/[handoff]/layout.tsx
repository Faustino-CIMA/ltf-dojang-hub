import type { Metadata } from "next";

export const metadata: Metadata = {
  referrer: "no-referrer",
};

export default function JoinSignLayout({ children }: { children: React.ReactNode }) {
  return children;
}
