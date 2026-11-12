/** Datasets: each is a set of datapoints on one subject, extracted for every company it applies to.
 *  One exists today. The registry lives here until a second set is defined; then it moves to the database. */
export type Dataset = { slug: string; name: string; summary: string; industries: string[]; href: string };

export const DATASETS: Dataset[] = [
  {
    slug: "workers-green-jobs",
    name: "Workers and Green Jobs",
    summary: "Workforce size and composition, pay, job security, safety, training, inclusion, and what the company says about green jobs.",
    industries: ["Banking", "Coal mining"],
    href: "/indicators/",
  },
];
