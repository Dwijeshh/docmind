import type { Metadata } from "next";
import "./styles.css";

export const metadata: Metadata = {
  title: "DocMind",
  description: "Evidence-grounded document Q&A",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
