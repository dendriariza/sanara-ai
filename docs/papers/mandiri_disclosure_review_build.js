const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType, HeadingLevel, AlignmentType, BorderStyle,
        ExternalHyperlink, LevelFormat, Footer, PageNumber } = require("docx");

const BODY = "Georgia", HEAD = "Arial", INK = "1A1A1A", MUTE = "555555", RULE = "BFC5BA", SOFT = "F3F5EE", DARK = "0F2A2C";
const SR25 = "https://bankmandiri.co.id/documents/20143/572643040/Final_SR+Bank+Mandiri+2025+-+English_Medium.pdf/8b05cde2-44df-2a29-585d-9cccfaf0e30a?t=1782995503475";
const SR24 = "https://bankmandiri.co.id/documents/20143/420931186/SR+Mandiri+2024+English_Lowres.pdf/d11f2502-103e-bbeb-e007-b330f7994185?t=1745463107485";
const SR22 = "https://bankmandiri.co.id/documents/20143/120927752/SR+Mandiri+Mar20b.pdf/afaf33df-ca83-e350-78a5-e99969af5d11?t=1679320769763";
const SBR25 = "https://www.bankmandiri.co.id/documents/38265486/429715132/Bank+Mandiri+Sustainability+Bond+Report+2025.pdf/1fc61a04-c577-6fac-85a4-80525b5ab451?t=1742293359288";
const GBR23 = "https://bankmandiri.co.id/documents/20143/120927752/Bank+Mandiri+Green+Bond+Report+2023+-+English.pdf/9ea1b429-7858-2536-b845-02dc7a19b6e7?t=1708523801132";
const FS25 = "https://www.bankmandiri.co.id/en/web/ir/audited-financials";
const AR25 = "https://www.bankmandiri.co.id/documents/38268824/0/AR+of+Bank+Mandiri+FY+2025+Page+180-187.pdf/b1ef82e4-b1fc-8d71-ecb4-7d9e7e7c1d93?t=1781253953997";
const MSCI = "https://www.thestar.com.my/business/business-news/2026/11/24/msci-says-no-decision-made-on-indonesia-market-downgrade-proposal";
const TDB = "https://thedigitalbanker.com/can-indonesia-win-back-foreign-investors-after-stock-market-turmoil";
const CRED = "https://credendo.com/en/knowledge-hub/indonesia-government-and-institutional-credibility-under-increasing-scrutiny";
const ESI = "https://indonesiabusinesspost.com/4849/policy/indonesia-urged-to-revise-green-taxonomy-to-support-credible-low-carbon-industry";

const t = (s, o = {}) => new TextRun({ text: s, font: BODY, size: 21, color: INK, ...o });
const link = (label, url) => new ExternalHyperlink({ link: url, children: [new TextRun({ text: label, font: BODY, size: 21, color: "1F4E79", underline: {} })] });
const src = (label, url, page) => link(label, page ? `${url}#page=${page}` : url);
// p("text", link, "text") : a body paragraph from strings and runs
const p = (...parts) => new Paragraph({ spacing: { after: 140, line: 300 }, children: parts.map((x) => (typeof x === "string" ? t(x) : x)) });
const h1 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: s, font: HEAD, size: 28, bold: true, color: DARK })] });
const h2 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: s, font: HEAD, size: 22, bold: true, color: DARK })] });
const li = (...parts) => new Paragraph({ numbering: { reference: "b", level: 0 }, spacing: { after: 80, line: 290 }, children: parts.map((x) => (typeof x === "string" ? t(x) : x)) });
const num = (...parts) => new Paragraph({ numbering: { reference: "n", level: 0 }, spacing: { after: 80, line: 290 }, children: parts.map((x) => (typeof x === "string" ? t(x) : x)) });
const b = (s) => t(s, { bold: true });
const tb = (s) => new TextRun({ text: s, font: BODY, size: 19, bold: true, color: INK });
const num2 = (...parts) => new Paragraph({ numbering: { reference: "n2", level: 0 }, spacing: { after: 80, line: 290 }, children: parts.map((x) => (typeof x === "string" ? t(x) : x)) });
const note = (s) => new Paragraph({ spacing: { after: 160 }, children: [new TextRun({ text: s, font: HEAD, size: 16, color: MUTE })] });

const W = 9360, bd = { style: BorderStyle.SINGLE, size: 4, color: RULE }, BORD = { top: bd, bottom: bd, left: bd, right: bd };
function table(widths, head, rows, opts = {}) {
  const cell = (v, w, isHead, right) => new TableCell({ width: { size: w, type: WidthType.DXA }, borders: BORD, margins: { top: 60, bottom: 60, left: 100, right: 100 },
    shading: isHead ? { type: ShadingType.CLEAR, fill: DARK, color: "auto" } : undefined,
    children: [new Paragraph({ alignment: right ? AlignmentType.RIGHT : AlignmentType.LEFT, children: (Array.isArray(v) ? v : [v]).map((x) => typeof x === "string"
      ? new TextRun({ text: x, font: isHead ? HEAD : BODY, size: isHead ? 17 : 19, bold: isHead, color: isHead ? "FFFFFF" : INK }) : x) })] });
  const r = opts.right || [];
  return new Table({ width: { size: W, type: WidthType.DXA }, columnWidths: widths, rows: [
    new TableRow({ tableHeader: true, children: head.map((v, i) => cell(v, widths[i], true, r.includes(i))) }),
    ...rows.map((row) => new TableRow({ children: row.map((v, i) => cell(v, widths[i], false, r.includes(i))) }))] });
}
const gap = () => new Paragraph({ spacing: { after: 120 }, children: [] });

const C = [];
C.push(new Paragraph({ spacing: { after: 60 }, children: [new TextRun({ text: "SANARA INTELLIGENCE · WORKING PAPER · DRAFT", font: HEAD, size: 16, bold: true, color: MUTE })] }));
C.push(new Paragraph({ spacing: { after: 100 }, children: [new TextRun({ text: "Bank Mandiri: what its sustainable finance disclosures establish, and a screening framework for a foreign equity holder", font: HEAD, size: 38, bold: true, color: DARK })] }));
C.push(new Paragraph({ spacing: { after: 60 }, border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: DARK, space: 6 } }, children: [new TextRun({ text: "27 November 2026 · Figures as printed in the bank's published reports for 2020 to 2025", font: HEAD, size: 18, color: MUTE })] }));
C.push(note("Status: not reviewed. Figures were read by machine from the bank's reports and checked against each other; no person has reviewed them and the bank was not consulted. This paper is a disclosure review. It is not an audit, a rating or investment advice."));

C.push(h1("1. Summary"));
C.push(p("Bank Mandiri's sustainability disclosures are extensive and, on arithmetic, largely consistent: ten of twelve checks of printed parts against printed totals tie, and all sixteen checks on its bond allocation reports tie. What they establish is narrower than their headline figures suggest, and several questions a foreign equity holder would ask are not answered in print."));
C.push(li(b("Scale. "), "Sustainable financing was IDR315.8 trillion at the end of 2025, 21.1% of total loans. The share has fallen from 24.8% in 2021 because total loans grew faster (96% against 79% since 2020)."));
C.push(li(b("Composition. "), "Of the IDR166.2 trillion green portfolio, 70% is one category, natural resources and land use. Green lending outside that category is 3.4% of total loans, up from 1.4% in 2022. The social portfolio (IDR149.6 trillion) is almost entirely lending to small businesses."));
C.push(li(b("Labels. "), "Loans sold under a green, social or sustainability-linked label total at most IDR10.2 trillion, 6% of the green book. The rest is ordinary lending counted under an official category."));
C.push(li(b("Funding. "), "Labelled funding of IDR28.3 trillion covers 17% of the green book. All four labelled instruments with a printed maturity have a series falling due in 2026."));
C.push(li(b("Use of proceeds. "), "Allocation is reported by category only. No report names a borrower or project, and the 2023 green bond's proceeds are reported as refinancing of existing loans."));
C.push(li(b("Fossil exposure. "), "The reports print financed emissions by sector but no rupiah exposure to coal. Coal financed emissions rose from 0.55 to 1.04 million tCO2e between 2023 and 2025, while the share of the loan book measured rose from 44.4% to 60.9%."));
C.push(li(b("For an equity holder. "), "The sustainability evidence is one of four layers. Two others, the market's index status and state control of the bank, are currently the larger open questions and sit outside the bank's own disclosure."));

C.push(h1("2. Scope and method"));
C.push(p("Nine documents were read, 201 pages in total: the Sustainability Reports for 2025, 2024 and 2022, the Sustainability Bond Reports for 2023, 2024 and 2025 with the 2025 annual review, the Green Bond Report 2023, and three pages of the 2025 audited financial statements. Each selected page was read twice, once from its text and once from its image. A figure is used only where both readings agree and the figure is found on the cited page. Where one report prints a figure with two values, or a later report prints a different value for the same year, both are recorded."));
C.push(p("Limits. The annual report was not read in full, so capital, liquidity, earnings quality and the loan book by sector are outside this paper except for the ratios cited. The review rests on what the bank prints; no records, controls or loan files were tested. Three items are withheld pending review by a person and are listed in section 5."));

C.push(h1("3. The setting a foreign equity holder enters"));
C.push(h2("Ownership and control"));
C.push(p("At 31 December 2025 the bank's annual report shows PT Danantara Asset Management (Persero) holding 52% of the shares and the Indonesia Investment Authority 8%. The Republic of Indonesia holds one Series A share carrying special rights over key corporate decisions and is described as the ultimate beneficial owner (", src("Annual Report 2025, shareholder composition", AR25), "). A foreign holder is therefore a minority shareholder in a state-controlled bank. How far lending priorities are set by state policy is not addressed in the documents read."));
C.push(h2("Market status"));
C.push(p("On 15 October 2026 MSCI opened a consultation on reclassifying Indonesia from Emerging Market to Standalone Market. On 24 November it said no decision had been made, that the consultation stays open until 30 April 2027, and that it expects to announce a decision on or before 30 June 2027 (", link("Reuters via The Star, 24 November 2026", MSCI), "). Reporting on the proposal cites market transparency, concentrated share ownership and suspected coordinated trading; regulators have announced disclosure of holders above 1%, finer investor classification and a planned 15% minimum free float (", link("The Digital Banker", TDB), "). A credit insurer's note this month records foreign investors' distrust of fiscal and monetary policy (", link("Credendo", CRED), "). These are country-level conditions. They affect the price and liquidity of any Indonesian share regardless of the issuer's own disclosure."));
C.push(h2("The label"));
C.push(p("Indonesia's sustainable finance taxonomy has been criticised for allowing mining and processing activity to be classed as transitional without a verified decarbonisation plan (", link("Energy Shift Institute, reported by Indonesia Business Post", ESI), "). The bank's sustainable financing figure follows the official national categories. A holder applying a stricter international standard should not assume the two agree."));

C.push(h1("4. What the disclosures establish"));
C.push(h2("4.1 Size and trend of sustainable financing"));
C.push(table([2600, 1127, 1127, 1127, 1127, 1126, 1126], ["", "2020", "2021", "2022", "2023", "2024", "2025"], [
  ["Sustainable financing, IDR trillion", "176.1", "205.4", "228.8", "264.1", "292.5", "315.8"],
  ["Share of total loans, %", "23.1", "24.8", "24.5", "24.3", "22.32", "21.11"],
  ["Sustainable financing, 2020 = 100", "100", "117", "130", "150", "166", "179"],
  ["Total loans (implied), 2020 = 100", "100", "109", "123", "143", "172", "196"],
  ["Gross bad-loan ratio, bank only, %", "3.29", "2.81", "1.88", "1.02", "0.97", "0.96"]], { right: [1, 2, 3, 4, 5, 6] }));
C.push(note("Sources: Sustainability Report 2025 p. 406; 2024 p. 283; 2022 p. 98 to 99; audited financial statements 2025 p. 512. Total loans are not printed beside the sustainable figure; they are implied from the bank's own share."));
C.push(p("The 2025 figure exceeded the bank's printed target of IDR294.3 trillion (", src("SR 2025 p. 406", SR25, 406), "). The share of loans nonetheless fell for a fourth year. The bank states that sustainable products contributed 12.9% of revenue in 2025, against 7.4% in 2024, and that the bad-loan ratio of the sustainable portfolio was 0.01% (", src("SR 2025 p. 208", SR25, 208), "); the portfolio that ratio covers is not defined on the page."));

C.push(h2("4.2 What the green and social portfolios consist of"));
C.push(table([4160, 1300, 1300, 1300, 1300], ["Green book by category, IDR trillion", "2022", "2023", "2024", "2025"], [
  ["Natural resources and land use", "92.96", "102.41", "111.43", "115.66"], ["Eco-efficient products", "3.31", "5.35", "10.62", "15.05"],
  ["Renewable energy", "6.15", "9.73", "11.77", "12.88"], ["Clean transportation", "3.11", "3.93", "7.54", "10.30"],
  ["Green buildings", "0.02", "6.61", "6.27", "6.54"], ["Water and wastewater", "0.87", "1.17", "1.18", "5.79"],
  [[tb("Land use as share of green book")], "87%", "79%", "75%", "70%"], [[tb("Green outside land use, % of total loans")], "1.44", "2.47", "2.85", "3.38"]], { right: [1, 2, 3, 4] }));
C.push(note("Sources: Sustainability Report 2025 p. 406; 2024 p. 283."));
C.push(p("The land use category is where palm oil lending sits. The bank reports 199 palm oil customers holding ISPO or RSPO certification in 2025, down from 307 in 2023 (", src("SR 2025 p. 408", SR25, 408), "). How much of the IDR115.7 trillion is lent to certified customers cannot be stated: the loan balances are printed in a unit that appears wrong by a factor of a thousand, and the figure is withheld until confirmed. Renewable energy, the category an outside reader most associates with green lending, is IDR12.9 trillion, 8% of the green book and under 1% of total loans. The social portfolio of IDR149.6 trillion is IDR140.1 trillion of lending to micro, small and medium enterprises plus IDR9.6 trillion of other activity (", src("SR 2025 p. 407", SR25, 407), ")."));

C.push(h2("4.3 Labelled products"));
C.push(p("Sustainability-linked loans (IDR4.11 trillion), green loans (IDR3.80 trillion), electric vehicle financing (IDR1.28 trillion), green mortgages (IDR0.71 trillion) and social loans (IDR0.25 trillion) total IDR10.2 trillion in 2025 (", src("SR 2025 p. 407 to 408", SR25, 407), "). The report describes green and sustainability-linked loans as limits, not balances, so the total is an upper bound. Electric vehicle financing is printed as IDR1,282 billion on one page and IDR1.8 trillion on another (p. 408 and p. 214)."));

C.push(h2("4.4 Labelled funding"));
C.push(table([3400, 1700, 1500, 2760], ["Instrument", "Size", "Orders / offer", "Note"], [
  ["Sustainability Bond USD (2021)", "USD300 million", "8.3 times", "Series due 2026"], ["ESG Repo USD (2022)", "USD500 million", "not printed", ""],
  ["Green Bond IDR Phase 1 (2023)", "IDR5 trillion", "3.7 times", "Series due 2026 and 2028"], ["Green Bond IDR Phase 2 (2025)", "IDR5 trillion", "2.55 times", "Series due 2026 and 2028"],
  ["Sustainability Bond IDR Phase 1 (2025)", "IDR5 trillion", "3.1 times", "Series due 2026, 2028 and 2030"], ["Sustainability-linked facility, overseas branches (2025)", "USD339 million", "n/a", ""]]));
C.push(note("Sources: Sustainability Report 2025 p. 8, 25, 208 to 212, 469; Sustainability Bond Reports 2023 to 2025 p. 5; Green Bond Report 2023 p. 5."));
C.push(p("Labelled funding outstanding rose from IDR17.3 trillion in 2023 to IDR28.3 trillion in 2025, and labelled securities are 47.07% of all securities the bank has issued (", src("SR 2025 p. 406 to 407", SR25, 406), "). Against a green book of IDR166.2 trillion that is 17%: most green lending is funded from deposits and general funding. Demand at issue has narrowed from 8.3 times in 2021 to 2.55 times for the 2025 green bond."));

C.push(h2("4.5 Where bond proceeds went"));
C.push(p("Each allocation report states that proceeds are fully allocated and gives amounts by category. None names a borrower, a project or a location. The category mix moves between reports. For the 2021 US dollar sustainability bond, 35% of the allocation changed category between December 2022 and October 2025: sustainable cities and communities rose from 18% to 49% of proceeds, renewable energy fell from 44% to 31%, and gender equality, 5% in the first report, is absent from the last (", src("Sustainability Bond Report 2025 p. 6", SBR25, 6), "). For the 2023 green bond, IDR4,988 billion is split between renewable energy (56%) and natural resources and land use (44%) at October 2025, and both lines are labelled as refinancing of loans made in 2019 and 2023 (", src("SR 2025 p. 458", SR25, 458), "; ", src("Green Bond Report 2023 p. 6", GBR23, 6), "). The framework carries a second-party opinion from Sustainalytics, which also reviews the allocation reports (", src("SBR 2025 p. 4 and 10", SBR25, 4), ")."));

C.push(h2("4.6 Fossil-linked exposure and stated policy"));
C.push(table([3760, 1400, 1400, 1400, 1400], ["Financed emissions", "2023", "2024", "2025", "Unit"], [
  ["Total", "18.1", "19.4", "20.3", "Mt CO2e"], ["Coal", "0.55", "0.63", "1.04", "Mt CO2e"], ["Oil and gas", "1.38", "1.22", "3.14", "Mt CO2e"],
  ["Power generation", "2.38", "2.23", "2.27", "Mt CO2e"], ["Share of loan book measured", "44.4", "56.1", "60.9", "%"], ["Intensity", "31.83", "26.40", "23.12", "tCO2e per IDR billion"]], { right: [1, 2, 3] }));
C.push(note("Source: Sustainability Report 2025 p. 411. Each report year uses financing data from the December before."));
C.push(p("Absolute financed emissions rose while intensity fell, and part of the rise reflects wider measurement. Two figures were restated between reports by small amounts (coal for 2024 from 0.62 to 0.63; power generation for 2023 from 2.40 to 2.38). The bank states that it does not finance new mining operations in the exploration phase (", src("SR 2024 p. 142", SR24, 142), "), that financing of new coal-fired plants with the state utility as buyer must consider alignment with the coal phase-out strategy, and that it targets net zero in financing by 2060 or sooner (", src("SR 2025 p. 187", SR25, 187), ", ", src("p. 111", SR25, 111), "). Sustainability targets are stated to be linked to directors' remuneration (", src("p. 120", SR25, 120), "). No rupiah figure for coal lending and no dated interim target for financed emissions was located in the documents read."));

C.push(h1("5. How far the reports agree with themselves"));
C.push(li(b("Arithmetic. "), "Ten of twelve checks tie. For 2024 the twelve printed categories add to IDR292,007 billion against a printed total of IDR292,507 billion, and the social portfolio's parts add to IDR143,192 billion against a printed IDR144 trillion."));
C.push(li(b("Printed two ways. "), "The sustainable share of loans differs in the second decimal between two pages for 2022, 2023 and 2024; electric vehicle financing differs as noted above."));
C.push(li(b("Restated. "), "Five figures. The material one is labelled funding: the 2024 report printed IDR5,000 billion for 2023 and the 2025 report prints IDR17,318 billion, because the line changed from the amount raised in the year to the amount outstanding. The two series are not comparable."));
C.push(li(b("Step changes. "), "Green buildings moved from IDR16 billion in 2022 to IDR6,612 billion in 2023 with no explanation located."));
C.push(li(b("Withheld pending review. "), "Certified palm oil loan balances (unit); a second, much smaller financed emissions figure printed under the same label in the 2025 report; mining sector loans, which are consolidated while the green figures are bank only."));

C.push(h1("6. What the disclosures do not establish"));
C.push(num("Who received bond proceeds, and whether refinanced loans meet the framework's criteria at the level of the borrower."));
C.push(num("The rupiah size of coal, oil and gas lending, and so the weight of fossil sectors beside the green book."));
C.push(num("The share of the land use category lent to certified palm oil customers, and the basis on which the rest qualifies."));
C.push(num("Financed emissions on the 39.1% of the loan book not yet measured."));
C.push(num("Any interim target for financed emissions before 2060."));
C.push(num("Whether the sustainable portfolio's bad-loan ratio of 0.01% covers the whole IDR315.8 trillion."));
C.push(num("How far state ownership directs lending toward national programmes, and how that interacts with the bank's stated sustainability criteria."));

C.push(h1("7. A screening framework for a foreign equity holder"));
C.push(p("The framework is risk-based: it orders the questions by how much each can move the outcome for a minority shareholder, and it records for each the strength of the evidence, not a score. Evidence levels: 1, read from public reports; 2, confirmed by the bank in writing; 3, supported by documents the bank has provided; 4, covered by an independent assurer. Everything in this paper is at level 1 except where an external reviewer is named."));
C.push(table([1750, 2700, 2910, 2000], ["Layer", "Question", "What is established for Bank Mandiri", "Status"], [
  [[tb("A. Market access")], "Will the market remain in the indices and remain tradable in size?", "MSCI consultation open; decision due by 30 June 2027. Reforms announced on ownership disclosure and free float.", "Open. Outside the bank's control."],
  [[tb("B. Control")], "Who controls the bank and what rights does a minority holder have?", "52% Danantara Asset Management, 8% Indonesia Investment Authority; the state holds a special share.", "Established as fact. Effect on lending policy not disclosed."],
  [[tb("C. Franchise and financial quality")], "Is the earnings base sound?", "Net profit IDR56.3 trillion and total assets IDR2,830 trillion in 2025; gross bad-loan ratio 0.96%. Capital, liquidity and sector concentration not read.", "Partly. Requires the audited statements in full."],
  [[tb("D1. Sustainability exposure")], "What is the bank exposed to through its loan book?", "Financed emissions by sector on 60.9% of loans; no rupiah fossil exposure; 70% of the green book in one category.", "Partly disclosed."],
  [[tb("D2. Sustainability management")], "What has it committed to, against what measure?", "Net zero in financing by 2060; no interim target located; exploration-phase mining excluded; pay linkage stated.", "Stated. Interim path not disclosed."],
  [[tb("D3. Evidence quality")], "Do the numbers agree, and who has checked them?", "10 of 12 arithmetic checks tie; bond reports externally reviewed; five restatements, one from a change of definition.", "Largely consistent at level 1; bond reports at level 4."]]));
C.push(gap());
C.push(p("Read in order, the framework says that the sustainability layer is not where the decisive uncertainty lies today. Layers A and B are binary in effect and unresolved until mid-2027 at the earliest; layer D is where an investor can do work now, because the gaps are specific and the bank can close them by publishing figures it already holds."));
C.push(h2("Questions that would raise the evidence level"));
C.push(num2("Publish, for each labelled bond, the borrowers or at least the number of borrowers and the largest five by amount in each category."));
C.push(num2("State the outstanding loans to coal mining, coal-fired power and oil and gas in rupiah, on the same basis as the green book."));
C.push(num2("Confirm the unit of the certified palm oil loan table and state certified lending as a share of the land use category."));
C.push(num2("State the basis of the 0.01% bad-loan ratio."));
C.push(num2("Explain the change in green buildings between 2022 and 2023 and the 2024 difference of IDR500 billion in the category table."));
C.push(num2("Set out any interim financed emissions target and the date by which the remaining loan book will be measured."));

C.push(h1("8. Limitations"));
C.push(p("This paper reviews public disclosure and nothing else. It does not value the shares, forecast earnings or assess credit quality, and it should not be used as a recommendation to buy, hold or sell. Market facts in section 3 are taken from the sources linked and were current on 27 November 2026. Figures in sections 4 and 5 were read by machine and have not been reviewed by a person; each can be checked against the page cited."));

C.push(h1("Sources"));
[["Bank Mandiri, Sustainability Report 2025", SR25], ["Bank Mandiri, Sustainability Report 2024", SR24], ["Bank Mandiri, Sustainability Report 2022", SR22], ["Bank Mandiri, Sustainability Bond Report 2025", SBR25],
 ["Bank Mandiri, Green Bond Report 2023", GBR23], ["Bank Mandiri, audited financial statements", FS25], ["Bank Mandiri, Annual Report 2025, shareholder composition", AR25],
 ["Reuters via The Star, MSCI says no decision made on Indonesia market downgrade proposal, 24 November 2026", MSCI], ["The Digital Banker, Can Indonesia win back foreign investors after stock market turmoil?", TDB],
 ["Credendo, Indonesia: government and institutional credibility under increasing scrutiny", CRED], ["Indonesia Business Post, Indonesia urged to revise green taxonomy", ESI]]
  .forEach(([l, u]) => C.push(li(link(l, u))));

const doc = new Document({
  styles: { default: { document: { run: { font: BODY, size: 21 } },
    heading1: { run: { font: HEAD, size: 28, bold: true }, paragraph: { spacing: { before: 320, after: 140 }, keepNext: true } },
    heading2: { run: { font: HEAD, size: 22, bold: true }, paragraph: { spacing: { before: 220, after: 100 }, keepNext: true } } } },
  numbering: { config: [
    { reference: "b", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 420, hanging: 260 } } } }] },
    { reference: "n2", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 420, hanging: 320 } } } }] },
    { reference: "n", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 420, hanging: 320 } } } }] }] },
  sections: [{ properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1300, bottom: 1300, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
      new TextRun({ text: "SANARA Intelligence · Draft, not reviewed · Not investment advice · Page ", font: HEAD, size: 15, color: MUTE }), new TextRun({ children: [PageNumber.CURRENT], font: HEAD, size: 15, color: MUTE })] })] }) },
    children: C }] });
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(process.argv[2], buf); console.log("written", process.argv[2]); });
