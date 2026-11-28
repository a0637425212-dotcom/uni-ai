import type { Metadata } from "next";
import { AuthCard } from "@/components/AuthCard";
import { VerifyEmail } from "@/components/AuthForms";

export const metadata: Metadata = { title: "Confirm your email" };

export default async function VerifyPage({ searchParams }: { searchParams: Promise<{ token?: string }> }) {
  const { token } = await searchParams;
  return (
    <AuthCard title="Confirm your email">
      <VerifyEmail token={token ?? ""} />
    </AuthCard>
  );
}
