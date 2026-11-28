import type { Metadata } from "next";
import { AuthCard } from "@/components/AuthCard";
import { SignupForm } from "@/components/AuthForms";

export const metadata: Metadata = { title: "Create an account" };

export default function SignupPage() {
  return (
    <AuthCard
      title="Create your account"
      subtitle="Optional: the extension works without one. An account adds skill preferences, synced history and device pairing."
      footer={
        <span>
          Already have an account?{" "}
          <a href="/login" className="text-accent hover:underline">
            Sign in
          </a>
        </span>
      }
    >
      <SignupForm />
    </AuthCard>
  );
}
