# DORA Article 30 review of 11 ICT providers' published contract terms

**To:** Head of Third-Party Risk · **Re:** what the vendors' own DORA paper does and does not give us · **Basis:** public documents retrieved 10 Dec 2026, with Microsoft's DPA, Product Terms and SLA added 18 Dec (links in `report.html`)

**Bottom line.** None of the 11 published DORA addenda can be signed as it stands. All of them cover the easy Article 30(2) items: security, cooperation, termination triggers and training. The gaps sit in the same four places: **incident-assistance cost, exit, audit, and service levels**. These cost the vendor money or control, so they are where we should spend negotiating time.

## Who is strongest on paper
- **Nasdaq FinTech** has the most complete paper. It is labelled clause by clause against Article 30 and covers 30(2) best (89%). It offers a 12-month extension at our option on exit. Its weak points are audit (once in any 12 months, 90 days' notice for on-site visits) and SLAs, which sit in a separate Service Level Addendum.
- **incident.io**: incident help is free when the incident is solely its fault, and there is a 60-business-day minimum termination notice. Exit assistance, however, is only "good faith negotiations" at our expense.
- **Cloud Software Group** and **Deutsche Börse** are next. CSG's exit clause has a trap, described below. Deutsche Börse is the only provider that puts a number in its DORA paper: a 98% availability target, which it only "aims to fulfill".
- **Commvault, KX and Pure Storage** are thinnest. KX's document mostly restates DORA and points back to the main agreement. Pure's addendum covers support services only.
- **Microsoft covers 67% of 30(2)** (3 met, 6 partial; a partial counts as half). It was 56% before its DPA, Product Terms and SLA were read. The SLA closed the service-level gap. No clause was found in the documents read for advance notice of data-location changes, data "authenticity", a format for returned data, or a description of the services. Incident pricing and regulator cooperation ("where appropriate and necessary") are weak in the wording itself. On 30(3) it covers 92%. The gap is 30(3)(c): no commitment was found that Microsoft tests its own continuity plans, only that its subcontractors test theirs. A reviewer should read section 7(e) of the Financial Services Amendment, which says the controls behind the plans are audited at least annually.
- **ICE and Amplitude only offer 30(2) terms.** If we classify either as supporting a critical or important function, there is no 30(3) paper to sign.

## Common gaps (count = vendors in scope)
1. **Incident assistance "at no additional cost or a cost determined ex-ante" (30(2)(f)) is partial for 8 of 11.** Microsoft prices it at "published support offerings current as of the date of the ICT Incident". Pure charges time and materials. Commvault gives 4 hours free, then its then-current rates. CSG makes us pay investigation costs. Only Tailscale, Amplitude and incident.io (partly) match the wording.
2. **Exit (30(3)(f)) is partial for 4 of 9 critical-scope vendors (KX, CSG, incident.io, Tailscale).** Committed transition periods are 30 days (Tailscale, at our expense), up to 3 months (Deutsche Börse), up to 6 months (Pure, KX) and 12 months month-to-month (Microsoft, Nasdaq, Commvault). incident.io offers only "good faith negotiations". **CSG owes us nothing unless we serve an exit notice at least 90 days before termination, and during transition we may only migrate, not run the business.** KX's six months of transition services are chargeable and are not available if KX terminates for cause.
3. **"Unrestricted" audit (30(3)(e)) is diluted for 7 of 9.** The dilutions are frequency caps (KX, Nasdaq, Pure), the vendor approving our auditor (incident.io), "if not satisfied with certificates first" (Pure), and "may entail" wording (Tailscale).
4. **Quantitative SLAs (30(3)(a)) were not found in 6 of 9 critical-scope packs.** One of the six, CSG, links to web pages for them. Nasdaq and Deutsche Börse point to an SLA addendum and an annex. Microsoft's separate SLA sets uptime percentages and service credits by service. Of the DORA documents themselves, only Deutsche Börse's states a number.
5. **Data location (30(2)(b)) often lives on a web page the vendor can edit**, such as a sub-processor list. Notice of change ranges from "at least ten days" (Tailscale) to "will be communicated" (incident.io).

## What to negotiate, in priority order
1. A **rate card attached to the contract** for incident assistance, or zero cost where the incident is the vendor's fault.
2. A **minimum 12-month transition at the existing price**, with no notice preconditions and continued business-as-usual use, available on every termination route.
3. Audit and access rights for us, our appointee and the regulator that are **not capped by frequency or subject to vendor approval**. Pooled audits and certificates should be offered as alternatives, not preconditions.
4. **At least 90 days' notice of location or subcontractor changes**, with a right to terminate without fees. Snapshot the location list into the contract rather than linking to a URL.
5. **SLA schedules incorporated by reference with version control**, with service credits or remediation when targets are missed.

## What a human must still check
- **All 102 cells in the review queue**, especially "partial" cells where the tool flagged weakening language.
- **Every "not found"**, which means "not found in these documents". The main agreement, DPA or SLA may contain it. Pull those documents before raising a gap with the vendor.
- **Order of precedence.** Most addenda prevail over the main agreement only for DORA-scoped services and only "to the extent of conflict". Microsoft's addendum supplements a Financial Services Amendment that I read in a 2021 reseller copy.
- **Whether the public version is what we would sign.** Several documents are web pages the vendor can change unilaterally (ICE: "may amend this Addendum at any time by providing notice").
- **Judgement calls the tool cannot make**, for example whether "published support offerings current at the date of the incident" counts as "determined ex-ante".

*How far to trust this: on 20 random cells checked by Claude Code against the source text (not by a person), the first version of the tool got 13 of 20 cells right, and its errors leaned towards over-crediting vendors. After fixes it got 11 of 12 fresh cells right. That is a small sample, so treat this as a triage tool that tells you where to read, not a legal opinion. Method and limits: README.md.*
