import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./style.css";
import type { Metadata } from "next";
export const metadata: Metadata = {
  title: "LekhaGuard · Purchase review",
  description: "Review printed invoice fields alongside their source pages.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
