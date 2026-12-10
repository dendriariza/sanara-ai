import { getData } from "@/lib/data";
import { BrandPage } from "@/components/Chrome";

export const revalidate = 300; // ISR: pages refresh from the database every 5 minutes

export default async function Methodology() {
  const db = getData();
  const [versions, stats] = await Promise.all([db.listMethodologyVersions(), db.stats()]);
  const v = versions[0];
  return (
    <BrandPage active="Methodology" kicker={<>Methodology</>} title={<>Disclosure scrutiny framework, v{v?.version ?? "0.1"}</>} lede={<>{v?.summary}</>} meta={<>Effective {v?.effective_from}<br />Status: working draft<br />Next review: on PSPK final issuance</>}>
      <div className="b-card b-prose" data-reveal>

      <div className="prose numbered" style={{ paddingTop: 8 }}>
        <h2>What is being assessed</h2>
        <p>
          SANARA Intelligence assesses the <em>quality, completeness and verifiability of sustainability disclosure</em>
          by Indonesian listed issuers. It does not rate environmental or social performance, and it does not produce a
          single ESG score. Each issuer receives a decomposable profile: six layers, each with its own tier and its own
          evidence trail, and an overall tier that is a rule-based roll-up rather than a weighted average.
        </p>

        <h2>Regulatory baseline</h2>
        <p>
          The completeness layer is measured against the disclosure mandate in force for the fiscal year assessed:
          POJK 51/POJK.03/2017 and its technical annex (SEOJK 16/2021) for FY2023–FY2025, transitioning to PSPK 1 and
          PSPK 2 (OJK's ISSB-aligned standards) as their phased effective dates arrive from 2027. The TKBI (Taksonomi
          untuk Keuangan Berkelanjutan Indonesia) is used only for the taxonomy-alignment layer, where the issuer's own
          classification claims are tested against the taxonomy's technical screening criteria.
        </p>

        <h2>The six layers</h2>
        <ol>
          <li><b>Completeness vs mandate.</b> Share of mandated disclosure elements present, by annex section, with "present but non-responsive" counted separately from "absent".</li>
          <li><b>Internal consistency.</b> Agreement of the same figure across annual report, sustainability report and IDX financial filings; boundary changes flagged, not penalised, when explained.</li>
          <li><b>Assurance credibility.</b> Existence, level (reasonable / limited), standard (ISAE 3000, AA1000AS) and scope of external assurance; provider independence; whether assured figures are the ones the issuer headlines.</li>
          <li><b>Commitment–action gap.</b> For each stated target: quantified? time-bound? baseline stated? progress reported against it in the following year? Capex or operating evidence consistent with the target?</li>
          <li><b>Specificity.</b> Density of verifiable claims per narrative page; use of boilerplate detected by cross-issuer text similarity.</li>
          <li><b>TKBI taxonomy alignment.</b> Whether green/transition classification claims are made, for what share of activity, and whether the technical screening criteria and do-no-significant-harm tests are evidenced. Coal-related "transition" claims are assessed against the taxonomy's own conditions, not against an external view of coal.</li>
        </ol>

        <h2>Evidence standard</h2>
        <p>
          No value enters the indicator store without a document identifier, page number and verbatim quote. Extraction
          is three-tier: deterministic routing of document sections, model-based page classification, and model-based
          targeted extraction with the model identifier and run id recorded on every row. A sample of rows per issuer
          per fiscal year is human-verified (<code>quote_verified</code>); the verified share is published on the
          coverage page. Restated figures are preserved as superseded rows, never overwritten.
        </p>

        <h2 id="checks">Evidence labels and outside checks</h2>
        <p>
          Every figure on a company page carries one label. <b>Reported</b>: printed in the company’s own report, linked to its page.
          <b> Checked</b> or <b>Differs</b>: compared with a source that does not come from the company, for the same thing and the same
          calendar year. <b>Outside estimate</b>: an independent figure that is not like for like, shown beside the report without a
          verdict. <b>Context</b>: outside data that describes a place or a sector, not the company.
        </p>
        <p>
          Coal production is compared with Global Energy Monitor’s annual output of the mines the company holds 50% or more of, and
          counts as checked within 5%; a year is compared only when mines without a GEM figure make up at most 10% of the company’s GEM
          output. GEM compiles output from company filings and government data, so agreement shows consistency rather than independent
          proof. Fugitive methane is compared with GEM’s emission-factor estimate and counts as checked within 25%. The workforce a report
          counts is set beside GEM’s mine workforce, which covers mine sites only and is partly modelled; it is flagged only when one is
          more than twice the other. A difference carries its cause where one is known (a change of boundary, a demerger, contractor
          volumes); a difference with no known cause is marked for review. Mining contractors are not compared on production, since
          the volume they report is moved for clients.
        </p>
        <p>
          Climate TRACE’s asset-level estimates are set beside the report in two ways. Fugitive methane from the mines the company holds
          50% or more of counts as checked within 25%, as with GEM. Scope 1 is compared with Climate TRACE’s figure for the same mines and
          the power plants the company holds 50% or more of; that figure covers only part of Scope 1, so a report below it is shown with
          the likely reason and not judged, since Climate TRACE’s mine figures are modelled.
        </p>
        <p>
          Hires carries two outside lines. One estimates the jobs a company’s own power projects imply: its share of each plant’s capacity in
          Global Energy Monitor’s trackers, times published jobs per megawatt (construction job-years for plants under construction or
          planned, permanent operating jobs for plants running), using the Institute for Sustainable Futures factors with the Non-OECD Asia
          multiplier. It is shown as a calculation, never counted, and split clean versus coal. The other, on the Transition topic, is BPS
          labour-force data on mining jobs in the coal provinces: a sector count that cannot separate coal from other mining, read only for
          the direction of dependence. Headcount by business unit, new hires and contractors’ commodity mix are read from the reports where printed.
        </p>
        <p>
          Land opened and reclaimed is checked from space. Each mine is outlined from published mining-footprint polygons, widened by
          1.5 km so newer pits fall inside. For every dry season (June to October) the Sentinel-2 passes are combined into one cloud-free
          picture at 20 m. A cell is bare when its vegetation index (NDVI) is below 0.30 and vegetated from 0.50; cells in between, water,
          and cells seen clear fewer than twice are left out. A cell that is vegetated one season and bare the next counts as newly bare,
          set beside the land the company says it opened; one that is bare and then vegetated counts as newly green, set beside the land it
          says it reclaimed. These are outside estimates and never counted in the stages: replanting takes one to three years to read as
          vegetated, natural regrowth and scrub clearing also count, and an outline can take in a neighbour’s ground. Where a site carries
          the oil-palm map (Descals et al. 2024, plantations as of 2021), plantation land is left out of newly green so replanting is not
          read as reclamation; it stays in newly bare, because mines also expand into old plantations. Within one company, ground two
          outlines share is counted once, for the nearer site. Mapped mine footprints do not say whose pit is whose, and splitting
          ground among neighbouring mines by distance or by the mine sizes GEM lists was tried and does not hold up, so each site is
          labelled instead: isolated when under a quarter of its outline lies nearer some other mine GEM lists, crowded otherwise.
          The satellite’s hectares are set beside a company’s own reclamation figures only when isolated sites carry 90% or more of
          its output; for now none do, and the figures describe the land around each mine. Sites with no mapped footprint near GEM’s
          point are not measured, and outlines grow to take in bare ground connected to the pit that the footprints missed.
          Tree cover lost inside isolated outlines comes from Global Forest Change (Hansen/UMD/Google/USGS/NASA): canopy of 30% or
          more in 2000, lost in a given year from any cause.
        </p>
        <p>
          Three checks compare what a report says with assets listed by GEM, read against the report’s own pages. Captive coal: whether
          the report discloses the coal plant that powers the company’s smelter, and its size. Proposed mines: whether the report mentions
          the new mines GEM lists as proposed. Licence and closure: where most of a company’s mine workers are at mines whose licence or
          contract ends by 2031, whether the report publishes a closure plan; GEM’s closing year is usually the licence end and licences
          are often extended, so the gap marked is the missing plan, not a closure. For banks, the coal policy stated in the bank’s own
          report is set beside the coal-plant finance GEM records since 2021: a policy that sets conditions is not contradicted by new
          deals; a stated exit followed by new deals is marked as differing.
        </p>

        <h2>Tiers and the NR state</h2>
        <p>
          Tiers A–D are assigned per layer only once the evidence threshold for that layer is met (minimum document set
          catalogued, minimum indicator coverage extracted and verified). Below threshold the layer is NR — not rated —
          and the overall tier is NR regardless of the other layers. NR is a statement about SANARA's evidence, not
          about the issuer.
        </p>

        <h2>Model risk governance</h2>
        <p>
          The extraction layer is treated as a model under SR 11-7 discipline: documented design, pre-deployment
          validation against a hand-extracted gold set, ongoing monitoring of disagreement rates by indicator and by
          language, and a change log tied to methodology versions. Governance mapping to IOSCO's 2021 recommendations
          on ESG ratings and data providers is maintained on the Governance page.
        </p>

        <h2>Versioning</h2>
        <table className="data" style={{ marginTop: 8 }}>
          <thead><tr><th>Version</th><th>Effective</th><th>Summary</th></tr></thead>
          <tbody>
            {versions.map((x) => (
              <tr key={x.version}><td className="mono">{x.version}</td><td className="mono">{x.effective_from}</td><td style={{ fontSize: 14 }}>{x.summary}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      </div>
    </BrandPage>
  );
}
