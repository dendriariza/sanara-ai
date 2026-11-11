import Link from "next/link";
import type { ReactNode } from "react";
import UserChip from "./UserChip";

const NAV = [
  { href: "/", label: "Compare" },
  { href: "/#banks", label: "Banks" },
  { href: "/indicators/", label: "Datapoints" },
  { href: "/ask/", label: "Sanara.AI" },
  { href: "/methodology/", label: "Method" },
];
const ALIAS: Record<string, string> = { Coverage: "Compare", Indicators: "Datapoints", Ask: "Sanara.AI", Methodology: "Method", Governance: "Method" };

export function TopBar({ active, sampleMode }: { active: string; sampleMode?: boolean }) {
  return (
    <>
      <div className="topbar">
        <div className="wrap row">
          <Link href="/" className="wordmark">Sanara <span>Intelligence</span></Link>
          <nav className="nav">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href} className={(ALIAS[active] ?? active) === n.label ? "active" : ""}>{n.label}</Link>
            ))}
            <UserChip />
          </nav>
        </div>
      </div>
      <div className="subbar">
        <div className="wrap row">
          <span><b>Universe</b> IDX · LQ45 initial</span>
          <span><b>Methodology</b> v0.1</span>
          <span><b>Model</b> investor-side, subscriber-pays</span>
          <span><b>Jurisdiction</b> OJK POJK 51 → PSPK 1/2</span>
        </div>
      </div>
      {sampleMode && (
        <div className="banner">
          <div className="wrap row">
            DEMO BUILD — rows marked SAMPLE are illustrative placeholders, not extracted data. Production hides them.
          </div>
        </div>
      )}
    </>
  );
}

export function Footer() {
  return (
    <footer className="wrap">
      <div>Sanara Intelligence · a project of SANARA Indonesia, New York</div>
      <div>A count of what is disclosed, not a score. Every value carries its report, page and quote. Banks were not consulted before publication. Not investment advice.</div>
    </footer>
  );
}

export function Page({ active, sampleMode, children }: { active: string; sampleMode?: boolean; children: ReactNode }) {
  return (
    <>
      <TopBar active={active} sampleMode={sampleMode} />
      <main className="wrap">{children}</main>
      <Footer />
    </>
  );
}

export function Status({ s }: { s: "covered" | "in_progress" | "not_covered" }) {
  const label = s === "covered" ? "Covered" : s === "in_progress" ? "In progress" : "Not covered";
  return <span className={`st ${s}`}><i />{label}</span>;
}

export function TierBadge({ t }: { t?: string | null }) {
  const v = t ?? "NR";
  return <span className={`tier ${v}`}>{v === "NR" ? "NR" : v}</span>;
}

export function fmt(n?: number | null, unit?: string | null) {
  if (n == null) return "—";
  if (unit === "IDR" && Math.abs(n) >= 1e9) {
    const [d, u] = Math.abs(n) >= 1e12 ? [1e12, "IDR tn"] : [1e9, "IDR bn"];
    return `${(n / d).toLocaleString("en-US", { maximumFractionDigits: 2 })} ${u}`;
  }
  const s = Math.abs(n) >= 1000 ? n.toLocaleString("en-US") : String(n);
  if (unit === "count") return s;
  return unit ? `${s}${unit === "%" ? "%" : " " + unit}` : s;
}

export const DISCLOSURE_LABEL: Record<string, string> = {
  disclosed_quantitative: "Disclosed", disclosed_qualitative: "Disclosed (qualitative)", partially_disclosed: "Partially disclosed",
  not_disclosed: "Not disclosed", not_applicable: "Not applicable",
};
