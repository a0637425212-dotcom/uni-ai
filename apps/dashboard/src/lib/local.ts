/**
 * The local Community Preview build (setup.bat writes NEXT_PUBLIC_UNI_LOCAL=1 to apps/dashboard/.env.local before
 * `next build`). A local install has no email provider: verification and reset emails aren't sent, so the
 * dashboard says what to do on this computer instead. A flag only: never put a key or a URL with a secret here.
 */
export const IS_LOCAL = process.env.NEXT_PUBLIC_UNI_LOCAL === "1";
