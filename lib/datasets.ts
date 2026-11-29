/** Datasets: each is a set of datapoints on one subject, extracted for every company it applies to.
 *  One is live. The others are shells: name, scope and industries, with definitions still to be written.
 *  The registry lives here until a second set has datapoints; then it moves to the database. */
import gpf from "@/lib/gpf/public.json";

export type Dataset = {
  slug: string; name: string; summary: string; covers: string[]; industries: string[];
  status: "live" | "development"; href: string;
  /** Set while a dataset is being piloted on one company: its page shows progress instead of the planned scope. */
  pilot?: { datapoints: number; company: string };
};

const shell = (slug: string, name: string, summary: string, covers: string[], industries: string[]): Dataset =>
  ({ slug, name, summary, covers, industries, status: "development", href: `/datasets/${slug}/` });

export const DATASETS: Dataset[] = [
  {
    slug: "workers-green-jobs",
    name: "Workers and Green Jobs",
    summary: "Workforce size and composition, pay, job security, safety, training, inclusion, what the company says about green jobs, and, for coal companies, how its workers are placed as the business moves away from coal.",
    covers: ["Workforce size and composition", "Pay and job security", "Health and safety", "Training and certification", "Inclusion", "Green jobs", "Workforce transition (coal mining, pilot)"],
    industries: ["Banking", "Coal mining"],
    status: "live",
    href: "/indicators/",
  },
  shell("climate-emissions", "Climate and Emissions",
    "Greenhouse gas emissions, energy use, reduction targets and the company's transition plan.",
    ["Scope 1, 2 and 3 emissions", "Energy use and renewable share", "Reduction targets and progress", "Transition plan", "Climate risk assessment"], ["All industries"]),
  {
    slug: "green-project-financing",
    name: "Green Project Financing",
    summary: "What banks count as green and sustainable lending, how they fund it, what they report on coal and financed emissions, and whether the figures agree from one report to the next.",
    covers: ["Sustainable and green lending by official category", "Green and sustainability bonds: use of proceeds and impact", "Financed emissions and fossil sector exposure", "Coal and sector lending policies", "Classification, external review and assurance"],
    industries: ["Banking"],
    status: "development",
    href: "/analysis/",
    pilot: { datapoints: gpf.counts.total, company: gpf.pilot.name },
  },
  shell("coal-transition-mine-closure", "Coal Transition and Mine Closure",
    "How coal companies are preparing for the end of mining: diversification, reclamation and closure.",
    ["Production and reserve life", "Revenue from non-coal business", "Land reclamation", "Mine closure plans and funds", "Workforce transition"], ["Coal mining"]),
  shell("governance-board", "Governance and Board",
    "Who runs the company and how they are overseen.",
    ["Board independence and diversity", "Executive and board pay", "Audit and internal control", "Oversight of sustainability", "Related-party transactions"], ["All industries"]),
  shell("ethics-anti-corruption", "Ethics and Anti-Corruption",
    "Misconduct, how it is reported, and what it has cost the company.",
    ["Whistleblowing reports and outcomes", "Corruption cases", "Regulatory sanctions and fines", "Political contributions", "Anti-corruption training"], ["All industries"]),
  shell("water-waste-pollution", "Water, Waste and Pollution",
    "The company's direct environmental footprint beyond emissions.",
    ["Water withdrawal and discharge", "Hazardous and non-hazardous waste", "Spills and incidents", "Environmental sanctions", "PROPER rating"], ["Coal mining", "Other industrial companies"]),
  shell("land-biodiversity-deforestation", "Land, Biodiversity and Deforestation",
    "Land the company disturbs or finances, and what is restored.",
    ["Land disturbed and rehabilitated", "Forest-area permits", "Operations in or near protected areas", "Biodiversity programmes", "Lending policies on deforestation"], ["Coal mining", "Banking"]),
  shell("community-human-rights", "Community and Human Rights",
    "The company's effect on the people around its operations.",
    ["Community investment", "Land disputes and resettlement", "Grievance mechanisms and cases", "Indigenous peoples", "Human rights due diligence"], ["All industries"]),
  shell("customers-privacy-inclusion", "Customers, Privacy and Inclusion",
    "How banks treat customers and who they reach.",
    ["Customer complaints and resolution", "Data breaches and privacy", "MSME and inclusion lending", "Consumer-protection sanctions"], ["Banking"]),
  shell("tax-payments-government", "Tax and Payments to Government",
    "What the company pays to the state.",
    ["Corporate income tax", "Royalties and levies", "Dividends to the state", "Tax disputes"], ["All industries"]),
];

/** Slugs that were renamed. The old address forwards to the new one. */
export const MOVED: Record<string, string> = { "financed-emissions-coal-exposure": "green-project-financing" };
