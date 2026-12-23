import Link from "next/link";
import { ArrowRight, QrCode, Store } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { DetectionCircuit } from "@/components/DetectionCircuit";

const THREAT_VECTORS = [
  {
    num: "01",
    tag: "FAKE REFUND TRICK",
    title: "01 / \"Scan to Receive Money\" Lies",
    description:
      "A buyer on OLX or WhatsApp claims scanning their QR will send you a refund or advance. In reality, entering your UPI PIN always takes money OUT of your bank.",
    proof: "Catches the lie before your UPI app opens",
  },
  {
    num: "02",
    tag: "FAKE STICKER",
    title: "02 / Swapped Shop QR Stickers",
    description:
      "Fraudsters paste their own personal QR sticker over a shop counter or parking board, silently diverting your payment to a scammer's account.",
    proof: "Checks QR against the shop's registered UPI ID",
  },
  {
    num: "03",
    tag: "FAKE BANK LINK",
    title: "03 / Fake Bank KYC & Bill Links",
    description:
      "Scam SMS alerts about bank KYC expiry or electricity disconnection send lookalike website links or hidden payment triggers.",
    proof: "Spots fake bank websites & hidden redirects",
  },
];

export default function LandingPage() {
  return (
    <AppShell>
      {/* Hero Section */}
      <section className="max-w-[1360px] mx-auto px-4 sm:px-6 py-10 sm:py-14">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-center">
          {/* Hero Left Copy */}
          <div className="lg:col-span-6 flex flex-col gap-6">
            <div className="inline-flex items-center gap-2 self-start px-3 py-1 rounded border border-light-outline bg-light-surface-card">
              <span className="w-2 h-2 rounded-full bg-accent" />
              <span className="font-mono text-[11px] sm:text-xs text-light-on-surface-muted uppercase">
                CHECK BEFORE YOU ENTER YOUR UPI PIN
              </span>
            </div>

            <h1 className="font-headline text-3xl sm:text-5xl font-bold text-light-on-surface leading-[1.1] tracking-tight text-balance">
              Stop UPI QR &amp; Link Scams Before You Pay
            </h1>

            <p className="font-body text-base sm:text-lg text-light-on-surface-muted max-w-prose leading-relaxed">
              Got a QR code on WhatsApp, a buyer asking you to scan, or an urgent bank SMS?
              UpiSentry checks it in under a second and tells you in plain English whether
              money is leaving your account or going to a verified shop.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                href="/scan"
                className="inline-flex items-center justify-center gap-2 bg-light-primary text-light-on-primary px-6 py-3 rounded border border-light-primary font-headline text-sm font-semibold hover:bg-accent transition-colors"
              >
                <QrCode className="w-4 h-4" aria-hidden="true" />
                <span>Check a QR or Link Now</span>
              </Link>

              <Link
                href="/console"
                className="inline-flex items-center justify-center gap-2 bg-light-surface-card text-light-on-surface px-6 py-3 rounded border border-light-outline font-headline text-sm font-semibold hover:bg-light-surface-low transition-colors"
              >
                <Store className="w-4 h-4" aria-hidden="true" />
                <span>Shop QR Registry</span>
              </Link>
            </div>

            {/* Simple User Highlights */}
            <div className="grid grid-cols-3 gap-4 pt-6 border-t border-light-outline">
              <div className="flex flex-col gap-0.5">
                <span className="font-mono text-xl sm:text-2xl font-semibold text-light-on-surface tabular-nums">
                  &lt; 1 sec
                </span>
                <span className="font-body text-xs text-light-on-surface-muted">
                  Safety Check Speed
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="font-mono text-xl sm:text-2xl font-semibold text-light-on-surface tabular-nums">
                  3 Scams
                </span>
                <span className="font-body text-xs text-light-on-surface-muted">
                  Caught Before PIN
                </span>
              </div>
              <div className="flex flex-col gap-0.5">
                <span className="font-mono text-xl sm:text-2xl font-semibold text-light-on-surface tabular-nums">
                  Free
                </span>
                <span className="font-body text-xs text-light-on-surface-muted">
                  No Login Required
                </span>
              </div>
            </div>
          </div>

          {/* Hero Right: Interactive Safety Flow */}
          <div className="lg:col-span-6">
            <DetectionCircuit />
          </div>
        </div>
      </section>

      {/* 3 Common Scam Vectors */}
      <section
        id="threat-vectors"
        className="bg-light-surface-card border-y border-light-outline py-12 sm:py-14"
      >
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 flex flex-col gap-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-light-outline pb-6">
            <div className="flex flex-col gap-1">
              <span className="font-mono text-xs text-light-primary uppercase font-semibold">
                COMMON UPI TRICKS
              </span>
              <h2 className="font-headline text-2xl sm:text-3xl font-bold text-light-on-surface">
                Three Scams Normal UPI Apps Miss
              </h2>
            </div>
            <p className="font-body text-sm sm:text-base text-light-on-surface-muted max-w-md">
              Regular payment apps cannot read your WhatsApp messages or check if a shop&apos;s
              counter sticker was swapped. UpiSentry checks both before you pay.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-stretch">
            {THREAT_VECTORS.map((item) => (
              <article
                key={item.num}
                className="group bg-light-surface border border-light-outline rounded-md p-6 flex flex-col justify-between gap-5 hover:border-light-primary transition-colors"
              >
                <div className="flex flex-col gap-3">
                  <div className="flex items-center justify-between border-b border-light-outline pb-3">
                    <span className="font-mono text-base font-semibold text-light-primary tabular-nums">
                      {item.num}
                    </span>
                    <span className="font-mono text-xs text-light-on-surface-muted">
                      {item.tag}
                    </span>
                  </div>
                  <h3 className="font-headline text-lg font-bold text-light-on-surface">
                    {item.title}
                  </h3>
                  <p className="font-body text-sm text-light-on-surface-muted leading-relaxed">
                    {item.description}
                  </p>
                </div>

                <div className="flex items-center justify-between gap-2 pt-2 border-t border-light-outline">
                  <span className="font-body text-xs text-light-on-surface font-medium">
                    {item.proof}
                  </span>
                  <Link
                    href="/scan"
                    className="inline-flex items-center gap-1 font-headline text-xs font-semibold text-light-primary hover:text-accent shrink-0"
                  >
                    <span>Check Now</span>
                    <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5" />
                  </Link>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Why Check Here First */}
      <section
        id="how-it-works"
        className="max-w-[1360px] mx-auto px-4 sm:px-6 py-12 sm:py-14"
      >
        <div className="obsidian-grid-bg text-dark-on-surface border border-dark-outline rounded-lg p-6 sm:p-8">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-dark-outline pb-6 mb-6">
            <div>
              <span className="font-mono text-xs text-dark-primary uppercase font-semibold">
                HOW IT PROTECTS YOU
              </span>
              <h2 className="font-headline text-xl sm:text-2xl font-bold text-dark-on-surface mt-1">
                See Exactly Where Your Money Goes Before Opening Your UPI App
              </h2>
            </div>
            <Link
              href="/scan"
              className="inline-flex items-center gap-1.5 font-headline text-xs font-semibold text-dark-primary hover:underline shrink-0"
            >
              <span>Open Safety Checker</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            <div className="bg-dark-surface-low border border-dark-outline rounded p-5 flex flex-col gap-2">
              <span className="font-mono text-xs text-dark-on-surface-muted uppercase">
                01 // SCAN OR UPLOAD
              </span>
              <h3 className="font-headline text-base font-bold text-dark-on-surface">
                Camera, Screenshot, or Link
              </h3>
              <p className="font-body text-sm text-dark-on-surface-muted leading-relaxed">
                Point your camera at any QR standee, upload a WhatsApp or payment app
                screenshot, or paste any suspicious payment link.
              </p>
            </div>

            <div className="bg-dark-surface-low border border-dark-outline rounded p-5 flex flex-col gap-2">
              <span className="font-mono text-xs text-dark-primary uppercase">
                02 // CATCH THE LIE
              </span>
              <h3 className="font-headline text-base font-bold text-dark-on-surface">
                Message vs. QR Check
              </h3>
              <p className="font-body text-sm text-dark-on-surface-muted leading-relaxed">
                We compare what the sender promised against what the QR code actually does
                when you enter your UPI PIN.
              </p>
            </div>

            <div className="bg-dark-surface-low border border-dark-outline rounded p-5 flex flex-col gap-2">
              <span className="font-mono text-xs text-emerald-400 uppercase">
                03 // PAY SAFELY IN 1 TAP
              </span>
              <h3 className="font-headline text-base font-bold text-dark-on-surface">
                Clear Green / Red Answer
              </h3>
              <p className="font-body text-sm text-dark-on-surface-muted leading-relaxed">
                If dangerous, payment is blocked. If verified safe, one tap opens your
                usual UPI app (GPay, PhonePe, or Paytm) to pay.
              </p>
            </div>
          </div>
        </div>
      </section>
    </AppShell>
  );
}
