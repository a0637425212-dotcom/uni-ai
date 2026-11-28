import type { Metadata } from "next";
import { AuthCard } from "@/components/AuthCard";
import { LoginForm } from "@/components/AuthForms";

export const metadata: Metadata = { title: "Sign in" };

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ next?: string }> }) {
  const { next } = await searchParams;
  return (
    <AuthCard
      title="Sign in to UNI.AI"
      footer={
        <div className="flex flex-col gap-2">
          <a href="/forgot-password" className="text-fg-muted hover:text-fg">
            Forgot your password?
          </a>
          <span>
            New here?{" "}
            <a href="/signup" className="text-accent hover:underline">
              Create an account
            </a>
          </span>
        </div>
      }
    >
      <LoginForm next={next} />
    </AuthCard>
  );
}
