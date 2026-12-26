import type { Metadata } from "next";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import MotionProvider from "@/components/ui/MotionProvider";
import "@stream-io/video-react-sdk/dist/css/styles.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "SpeakAI: Real-Time AI Public Speaking Coach",
  description:
    "Practise with an AI coach that joins your video call, listens, watches and gives feedback on pace, eye contact, posture and filler words.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body
        className={`${GeistSans.variable} ${GeistMono.variable} antialiased bg-[#0B0F19] text-white min-h-screen`}
      >
        <MotionProvider>{children}</MotionProvider>
      </body>
    </html>
  );
}
