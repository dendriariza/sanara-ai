import { BrandPage } from "@/components/Chrome";

export const metadata = { title: "Sources — Sanara Intelligence" };

const SOURCES = [
  { name: "Company reports", role: "Reported", what: "Sustainability and annual reports published by each company, read page by page. Every reported figure links to its page.", current: "Reports for fiscal years 2022 to 2025", licence: "Published by the companies", url: null },
  { name: "Global Energy Monitor: Global Coal Mine Tracker", role: "Checks and outside estimates", what: "Every Indonesian coal mine with its owners, annual output, workforce and methane estimate. Used to check coal production, to estimate the workforce at each company’s mines and its mines’ methane, and to place mines in districts. About four in five mine workforce figures are GEM’s model estimates, not reported counts; GEM’s output figures are often compiled from company filings.", current: "August 2026 release; ownership tracker November 2026", licence: "CC BY 4.0", url: "https://globalenergymonitor.org/projects/global-coal-mine-tracker/" },
  { name: "BPS-Statistics Indonesia: Sakernas", role: "Context", what: "The national labour force survey: people employed by district (three broad sectors) and by province and sector, and open unemployment by district where the province publishes it. Used for district exposure: coal-mine workforce as a share of district employment.", current: "August 2025 (district employment), February and August rounds to 2026", licence: "Public, via the BPS WebAPI", url: "https://webapi.bps.go.id/developer/" },
  { name: "Global Energy Monitor: Global Integrated Power Tracker and Global Coal Plant Tracker", role: "Outside estimates", what: "Every Indonesian power unit by fuel, with owners, status, start year, planned retirement and, for coal, whether the plant powers its owner’s own industry (captive). Used for each company’s power plants by fuel and stage, its captive coal, and the Coal power in Indonesia topic. Utility-scale plants only: small on-site solar is mostly missing.", current: "Integrated Power September 2026; Coal Plant July 2026", licence: "CC BY 4.0", url: "https://globalenergymonitor.org/projects/global-integrated-power-tracker/" },
  { name: "Global Energy Monitor: Global Coal Project Finance Tracker", role: "Outside estimates", what: "Loans, refinancing and equity behind coal power plants, with financier, year and, where public, amount. Used for the Who finances coal power topic. A floor, not a total: many financiers and amounts are unidentified, and lending to coal miners is not covered.", current: "August 2026 release", licence: "CC BY 4.0", url: "https://globalenergymonitor.org/projects/global-coal-project-finance-tracker/" },
  { name: "Energy sector employment factors (ISF, UTS)", role: "Calculated Hires estimate", what: "Jobs per MW by technology: construction job-years and permanent operating jobs (Rutovitz, Dominish and Downes 2015, Calculating global energy sector jobs, Table 1), with the Non-OECD Asia regional multiplier (Table 6). Applied to GEM capacity at each company's share to show the jobs its own power projects imply, clean versus coal. The source calls the factors indicative.", current: "2015 methodology update", licence: "Published report, cited", url: "https://opus.lib.uts.edu.au/bitstream/10453/43718/1/Rutovitzetal2015Calculatingglobalenergysectorjobsmethodology.pdf" },
  { name: "Copernicus Sentinel-2", role: "Checks and outside estimates", what: "Surface reflectance imagery (level 2A) at 10 to 20 m, read through Microsoft Planetary Computer. Dry-season composites measure land opened and land turned green at each mine; pictures show it. Contains modified Copernicus Sentinel data.", current: "Dry seasons 2019–2025; latest picture refreshed monthly", licence: "Copernicus open licence", url: "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a" },
  { name: "Global mining footprint (Tang and Werner, 2023)", role: "Mine outlines", what: "74,548 polygons of mine pits, dumps, ponds and plant mapped from high-resolution imagery, used to outline the area watched at each mine.", current: "Zenodo record 7894216 (2023)", licence: "CC BY 4.0", url: "https://zenodo.org/records/7894216" },
  { name: "Global oil palm extent (Descals et al., 2024)", role: "Mask for the satellite check", what: "Industrial and smallholder oil palm at 10 m as of 2021, with planting year. Plantation land inside a mine outline is left out of newly green, so replanting is not read as reclamation.", current: "v1.2, Zenodo record 13379129 (August 2024)", licence: "CC BY 4.0", url: "https://zenodo.org/records/13379129" },
  { name: "Global Forest Change (Hansen et al.)", role: "Satellite check context", what: "Annual tree cover loss at 30 m since 2001, from Landsat. Hectares of tree cover lost inside isolated mine outlines, from any cause. Source: Hansen/UMD/Google/USGS/NASA.", current: "v1.13 (2000–2025)", licence: "CC BY 4.0", url: "https://glad.earthengine.app/view/global-forest-change" },
  { name: "Climate TRACE", role: "Checks and outside estimates", what: "Independent, asset-level emission estimates for Indonesian coal mines and power plants, mostly modelled. Matched to companies through the GEM ownership paths Climate TRACE publishes, and set beside reported fugitive methane and Scope 1.", current: "v5.13 (published November 2026)", licence: "CC BY 4.0", url: "https://climatetrace.org/" },
  { name: "ESCO", role: "Definitions (in preparation)", what: "The European classification of skills and occupations, with green skills labelled. To give green-jobs claims one published definition across companies.", current: "Not yet loaded", licence: "Free to reuse (European Commission)", url: "https://esco.ec.europa.eu/" },
  { name: "Yahoo Finance", role: "Context", what: "Financial statements shown on the full datapoint pages.", current: "Four latest fiscal years", licence: "Attributed", url: null },
];

/** Sources: what each outside source covers, how current it is, and what it is used for on the company pages. */
export default function Sources() {
  return (
    <BrandPage active="Sources" wide kicker="Sources"
      title={<>Where every figure <span className="b-em" style={{ color: "var(--lime)" }}>comes from</span></>}
      lede="Company reports say what a company discloses. Outside sources check it, set an independent estimate beside it, or describe the place it operates in. Each is labelled for that use."
      meta={<>Sources<br /><b>{SOURCES.length}</b></>}>
      <div className="b-card" style={{ overflowX: "auto" }}>
        <table className="data">
          <thead><tr><th>Source</th><th>Used as</th><th>What it covers</th><th>How current</th><th>Licence</th></tr></thead>
          <tbody>{SOURCES.map((s) => (
            <tr key={s.name}><td>{s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer">{s.name}</a> : s.name}</td><td className="dim">{s.role}</td><td>{s.what}</td><td className="dim">{s.current}</td><td className="dim">{s.licence}</td></tr>
          ))}</tbody>
        </table>
      </div>
    </BrandPage>
  );
}
