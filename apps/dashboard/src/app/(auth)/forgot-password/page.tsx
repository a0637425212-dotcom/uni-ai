import type { Metadata } from "next";
import { AuthCard } from "@/components/AuthCard";
import { ForgotForm } from "@/components/AuthForms";
import { IS_LOCAL } from "@/lib/local";

export const metadata: Metadata = { title: "Reset your password" };

export default function ForgotPage() {
  return (
    <AuthCard
      title="Reset your password"
      subtitle={
        IS_LOCAL
          ? "This copy of UNI.AI runs on your computer and sends no email: reset the password on this computer instead."
          : "We'll email you a link that works for 30 minutes."
      }
      footer={
        <a href="/login" className="text-fg-muted hover:text-fg">
          Back to sign in
        </a>
      }
    >
      {IS_LOCAL ? (
        <ol className="flex list-decimal flex-col gap-2 pl-5 text-[14px] leading-[22px] text-fg">
          <li>
            Open the UNI.AI folder and double-click <code className="font-mono text-[13px]">reset-password.bat</code>.
          </li>
          <li>Type the account email, then the new password twice. Nothing is shown while you type.</li>
          <li>Come back here and sign in. Pair the extension again from Devices.</li>
        </ol>
      ) : (
        <ForgotForm />
      )}
    </AuthCard>
  );
}
