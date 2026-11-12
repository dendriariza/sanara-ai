import { Link } from "next-view-transitions";
import { notFound, redirect } from "next/navigation";
import { BrandPage } from "@/components/Chrome";
import { DATASETS } from "@/lib/datasets";

export function generateStaticParams() {
  return DATASETS.map((d) => ({ slug: d.slug }));
}

/** A dataset's page. Live sets go to their datapoint list; sets in development show their planned scope. */
export default async function DatasetPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const d = DATASETS.find((x) => x.slug === slug);
  if (!d) notFound();
  if (d.status === "live") redirect(d.href);
  return (
    <BrandPage active="Datasets" kicker={<><Link href="/datasets/">Datasets</Link> / In development</>}
      title={d.name} lede={d.summary}
      meta={<>Applies to<br /><b>{d.industries.join(", ")}</b></>}>
      <div className="b-card ds-shell" data-reveal>
        <h3>Planned scope</h3>
        <ul>{d.covers.map((c) => <li key={c}>{c}</li>)}</ul>
        <p className="st"><span className="pulse" aria-hidden />Datapoint definitions are being written. No company data has been collected for this dataset yet.</p>
        <Link href="/datasets/" className="b-pill">All datasets</Link>
      </div>
    </BrandPage>
  );
}
