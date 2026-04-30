import type { Metadata } from "next";
import "../styles/tokens.css";
import "./globals.css";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "Shory Simulator — UAE Insurance Marketing",
  description:
    "Synthetic-population engine that simulates UAE buyer reactions to marketing campaigns.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
