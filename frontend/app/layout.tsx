import "@fontsource-variable/inter/index.css";
import "@fontsource/source-serif-4/latin-400.css";
import "@fontsource/source-serif-4/latin-400-italic.css";
import "./globals.css";
import "@/features/submissions/submissions.css";
import "@/features/semantic/semantic.css";
import "@/features/matching/matching.css";
import "@/features/screening/screening.css";
import "@/features/review/review.css";
import "@/features/analysis/analysis.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "PeerLens AI · Academic peer review",
  description:
    "A private peer review workspace for authors, reviewers and editors.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
