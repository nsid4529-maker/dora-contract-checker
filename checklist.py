"""DORA Article 30 key contractual provisions, encoded as a machine-checkable checklist.

Each requirement carries:
  - `text`: the regulation wording, verbatim from the Official Journal (a test checks this against
    the cached copy in data/text/dora.txt);
  - `anchor`: a regex a clause must hit to count as being *about* this topic;
  - `elements`: the separate things Article 30 asks for. Each element is a tuple of regexes that must
    all hit the same clause. "met" needs every element; some-but-not-all gives "partial";
  - `downgrades`: wording that weakens the right (e.g. an audit capped at once a year against
    "unrestricted" audit rights). A hit turns "met" into "partial";
  - `core`: the element without which nothing else counts (e.g. notice *timing* is meaningless with no
    notice obligation). If it is missing the cell is "not found", or "partial" when the vendor explicitly
    labels a clause with this article. Defaults to no core element;
  - `exclude`: clauses hitting this are never evidence for the requirement (e.g. DORA Art 28(7)
    termination triggers mention "availability, authenticity, integrity and confidentiality" but are
    not data-protection commitments);
  - `notes`: wording a reviewer should look at but that is not by itself a gap (e.g. fees). A hit
    lowers confidence so the cell is sent to human review.
Patterns are deliberately simple and readable; they were tuned on the hand-checked cells
listed in README.md, which is why that accuracy figure is reported before and after tuning.
"""
from dataclasses import dataclass, field

EURLEX = "https://eur-lex.europa.eu/eli/reg/2022/2554/oj/eng#art_30"

COST_TERMS = (r"then[- ]current (rates|fees|prices|charges)|time[- ]and[- ]materials?|additional (fees|charges|costs?)"
              r"|at (the )?(customer'?s|your|subscriber'?s|recipient'?s) (own )?(cost|expense)|reimburse|chargeable"
              r"|professional services fees|statement of work")

# a percentage that is not a share of money or volumes
PERCENT = r"\d\s?(%|per ?cent)(?!\)? of ([\w'-]+ ){0,6}(fee|charge|price|cost|volume)s?\b)"


@dataclass(frozen=True)
class Requirement:
    id: str
    article: str
    name: str
    scope: str  # "all" = Art. 30(2), every ICT contract; "critical" = Art. 30(3), critical or important functions
    text: str
    anchor: str
    elements: dict[str, tuple[str, ...]]
    downgrades: dict[str, str] = field(default_factory=dict)
    notes: dict[str, str] = field(default_factory=dict)
    exclude: str | None = None
    core: str | None = None

    @property
    def para(self) -> str:  # "2" or "3"
        return self.article.split("(")[1].rstrip(")")

    @property
    def point(self) -> str:  # "a".."i"
        return self.article.split("(")[2].rstrip(")")


REQUIREMENTS: list[Requirement] = [
    Requirement(
        "2a", "30(2)(a)", "Service description & subcontracting conditions", "all",
        "a clear and complete description of all functions and ICT services to be provided by the ICT third-party "
        "service provider, indicating whether subcontracting of an ICT service supporting a critical or important "
        "function, or material parts thereof, is permitted and, when that is the case, the conditions applying to "
        "such subcontracting",
        anchor=r"descri(be|ption)|subcontract|sub-?processor|order form|statement of work",
        elements={
            "description of services": (r"descri(bed|ption)s? of (the |all )?(functions|services|ict services)"
                                        r"|(services?|functions) (are|is|shall be|will be) (as )?(set out|described|specified|detailed)"
                                        r"|(order form|statement of work|service description|product description|schedule)s?\b.{0,80}\b(descri|set out|specif)",),
            "subcontracting permitted + conditions": (r"subcontract|sub-?processor",
                                                      r"permit|consent|approv|condition|notif|object|prior|may (use|engage|appoint)"),
        },
    ),
    Requirement(
        "2b", "30(2)(b)", "Locations of service and data", "all",
        "the locations, namely the regions or countries, where the contracted or subcontracted functions and ICT "
        "services are to be provided and where data is to be processed, including the storage location, and the "
        "requirement for the ICT third-party service provider to notify the financial entity in advance if it "
        "envisages changing such locations",
        anchor=r"locations?\b|regions?\b|countr(y|ies)|data cent(er|re)|geograph",
        elements={
            "regions/countries of service and data": (r"locations?|regions?|countr(y|ies)|geograph",
                                                      r"process|stor|host|provid|perform"),
            "advance notice of location change": (r"locations?|regions?|countr(y|ies)|geograph",
                                                  r"\b(advance|prior|before)\b|in good time",
                                                  r"notif|notice|inform",
                                                  r"\bchang|relocat|\bmov(e|ing)\b|new (location|region|countr)"),
        },
    ),
    Requirement(
        "2c", "30(2)(c)", "Data availability, authenticity, integrity, confidentiality", "all",
        "provisions on availability, authenticity, integrity and confidentiality in relation to the protection of "
        "data, including personal data",
        anchor=r"confidentiality|integrity|authenticity|data protection|personal data|security measures"
               r"|technical and organi[sz]ational",
        elements={
            "availability": (r"\bavailability\b",),
            "authenticity": (r"authenticity",),
            "integrity": (r"\bintegrity\b",),
            "confidentiality": (r"confidentiality|confidential",),
            "personal data": (r"personal data|data protection|GDPR|data processing (agreement|addendum|terms)|\bDPA\b",),
        },
        exclude=r"weakness|adverse impact",  # termination triggers and incident definitions, not commitments
    ),
    Requirement(
        "2d", "30(2)(d)", "Data access, recovery & return on insolvency/termination", "all",
        "provisions on ensuring access, recovery and return in an easily accessible format of personal and "
        "non-personal data processed by the financial entity in the event of the insolvency, resolution or "
        "discontinuation of the business operations of the ICT third-party service provider, or in the event of the "
        "termination of the contractual arrangements",
        anchor=r"\b(return|retriev|export|recover|access|transfer|deliver)\w*\b.{0,120}\bdata\b|\bdata\b.{0,120}\b(return|retriev|export|recover|transfer|available)",
        elements={
            "access/recovery/return of data": (r"return|retriev|export|recover|access|transfer|deliver|make\b.{0,40}\bavailable",),
            "on insolvency/resolution/discontinuation": (r"insolven|resolution|discontinu|bankrupt|wind(ing)?[- ]up|ceas\w+ (to )?(trad|operat|business)",),
            "on termination": (r"terminat|expir",),
            "easily accessible format": (r"\bformat",),
        },
    ),
    Requirement(
        "2e", "30(2)(e)", "Service level descriptions", "all",
        "service level descriptions, including updates and revisions thereof",
        anchor=r"service[- ]levels?|\bSLAs?\b|uptime",
        elements={
            "service levels described": (r"(service[- ]levels?|\bSLAs?\b)\W{0,3}\s(are|is|shall|will|as set|set out|described|specified|defined|in accordance)"
                                         r"|service levels? for (each|the) services? (as )?(described|set out|specified)|applicable service levels|uptime|\d{2}(\.\d+)?\s?% (availability|uptime)",),
            "updates and revisions": (r"updat|revis|amend|\bchang|modif|from time to time",),
        },
        downgrades={"service levels only 'if applicable'": r"(service[- ]levels?|\bSLAs?\b)[^.;]{0,80}(if applicable|if any\b|where applicable)|(if applicable|where applicable)[^.;]{0,80}(service[- ]levels?|\bSLAs?\b)"},
        core="service levels described",
    ),
    Requirement(
        "2f", "30(2)(f)", "Incident assistance at no extra / ex-ante cost", "all",
        "the obligation of the ICT third-party service provider to provide assistance to the financial entity at no "
        "additional cost, or at a cost that is determined ex-ante, when an ICT incident that is related to the ICT "
        "service provided to the financial entity occurs",
        anchor=r"incident",
        elements={
            "assistance with ICT incidents": (r"assist|support|help|cooperat|co-operat",),
            "cost basis stated": (r"no (additional|extra|further) (cost|charge|fee)|free of charge|without (additional |extra )?(cost|charge)"
                                  r"|at no (additional |extra )?(cost|charge)|ex[- ]?ante|pre-?(determined|agreed)|rate card|price list"
                                  r"|(agreed|fixed|determined) (in advance|rates|fees)|at a cost determined|" + COST_TERMS,),
        },
        downgrades={"cost not fixed in advance": r"then[- ]current|time[- ]and[- ]materials?|reimburse|at (customer'?s|your) (own )?(cost|expense)|on a time|current as of the date"},
    ),
    Requirement(
        "2g", "30(2)(g)", "Full cooperation with competent & resolution authorities", "all",
        "the obligation of the ICT third-party service provider to fully cooperate with the competent authorities and "
        "the resolution authorities of the financial entity, including persons appointed by them",
        anchor=r"competent authorit|resolution authorit|supervisory authorit|regulators?\b|regulatory authorit",
        elements={
            "cooperation obligation": (r"cooperat|co-operat",),
            "competent/supervisory authorities": (r"competent authorit|supervisory authorit|regulators?\b|regulatory authorit",),
            "resolution authorities": (r"resolution authorit",),
        },
        downgrades={"cooperation is qualified": r"reasonabl\w* (cooperat|co-operat|assist)|(cooperat|co-operat)\w* reasonabl|commercially reasonable"
                                          r"|where (appropriate|necessary)|as appropriate"},
    ),
    Requirement(
        "2h", "30(2)(h)", "Termination rights & minimum notice periods", "all",
        "termination rights and related minimum notice periods for the termination of the contractual arrangements, "
        "in accordance with the expectations of competent authorities and resolution authorities",
        anchor=r"terminat",
        elements={
            "termination right": (r"(may|right to|entitled to|can|shall be entitled to) (\w+ ){0,3}terminat|terminat\w* (right|for cause)",),
            "notice period": (r"notice period|\d+\s*\)?\s*(calendar |business |working )?(days?|months?|weeks?)'?\s*(prior )?(written )?notice"
                              r"|(prior )?(written )?notice of (at least )?\w+|minimum notice",),
        },
    ),
    Requirement(
        "2i", "30(2)(i)", "Participation in security awareness & resilience training", "all",
        "the conditions for the participation of ICT third-party service providers in the financial entities' ICT "
        "security awareness programmes and digital operational resilience training in accordance with Article 13(6)",
        anchor=r"training|awareness",
        elements={
            "provider participates": (r"particip|attend|take part|engage|contribut",),
            "awareness / resilience training": (r"awareness|resilience training|training",),
        },
        notes={"participation carries fees": COST_TERMS},
    ),
    Requirement(
        "3a", "30(3)(a)", "Full SLAs with precise quantitative targets", "critical",
        "full service level descriptions, including updates and revisions thereof with precise quantitative and "
        "qualitative performance targets within the agreed service levels to allow effective monitoring by the "
        "financial entity of ICT services and enable appropriate corrective actions to be taken, without undue delay, "
        "when agreed service levels are not met",
        anchor=r"service[- ]levels?|\bSLAs?\b|uptime|performance targets?|key performance",
        elements={
            # a percentage only counts next to what it measures: "110% of fees" or ">10% of volumes" is not a target
            "quantitative targets": (r"(uptime|availability|service[- ]levels?|\bSLAs?\b)[^;]{0,80}" + PERCENT +
                                     r"|" + PERCENT + r"[^;]{0,80}(uptime|availability|service[- ]levels?)"
                                     r"|quantitative|performance targets?|metrics?|\bKPIs?\b",),
            "corrective action when missed": (r"correct|remed|service credits?|rectif|remediat",),
        },
        downgrades={"service levels only 'if applicable'": r"(service[- ]levels?|\bSLAs?\b)[^.;]{0,80}(if applicable|if any\b|where applicable)|(if applicable|where applicable)[^.;]{0,80}(service[- ]levels?|\bSLAs?\b)"},
        core="quantitative targets",
    ),
    Requirement(
        "3b", "30(3)(b)", "Notice of material developments & reporting", "critical",
        "notice periods and reporting obligations of the ICT third-party service provider to the financial entity, "
        "including notification of any development that might have a material impact on the ICT third-party service "
        "provider's ability to effectively provide the ICT services supporting critical or important functions in "
        "line with agreed service levels",
        anchor=r"notif|inform|report",
        elements={
            "notify of material developments": (r"\bnotif|\binform (the )?(customer|you|subscriber|recipient|financial entit)|\breport(s|ing)? to\b"
                                                r"|information to (the )?(customer|you|subscriber|recipient)",
                                                r"material(ly)? (adverse )?(impact|affect|effect|impair|change)|significant(ly)? (impact|affect)"),
            "notification timing": (r"without undue delay|promptly|immediately|as soon as|within \w+|\d+\s*(hours|days)|in advance|prior",),
        },
        core="notify of material developments",
        downgrades={"notice is passive or unspecific": r"status page|reasonable information|it is your obligation to subscribe"},
        exclude=r"\blocations?\b",  # location-change notices belong to 30(2)(b)
    ),
    Requirement(
        "3c", "30(3)(c)", "Tested business contingency plans & ICT security", "critical",
        "requirements for the ICT third-party service provider to implement and test business contingency plans and "
        "to have in place ICT security measures, tools and policies that provide an appropriate level of security for "
        "the provision of services by the financial entity in line with its regulatory framework",
        anchor=r"business continuity|contingency|disaster recovery|\bBCP\b|security (measures|polic|controls|tools)"
               r"|technical and organi[sz]ational",
        elements={
            "business contingency plans": (r"business continuity|contingency|disaster recovery|\bBCP\b",),
            "plans are tested": (r"business continuity|contingency|disaster recovery|\bBCP\b", r"\btest"),
            "ICT security measures": (r"security (measures|polic|controls|tools|programme|program)|technical and organi[sz]ational|information security",),
        },
        # a duty to make subcontractors test their plans is not the provider testing its own
        exclude=r"(require|ensure|procure)s? (that )?(its |any |all |the )?(important providers?|sub-?contractors?|sub-?processors?) [^.;]{0,60}\btest",
    ),
    Requirement(
        "3d", "30(3)(d)", "Participation in threat-led penetration testing (TLPT)", "critical",
        "the obligation of the ICT third-party service provider to participate and fully cooperate in the financial "
        "entity's TLPT as referred to in Articles 26 and 27",
        anchor=r"\bTLPT\b|threat[- ]led|penetration test",
        elements={
            "participate / cooperate": (r"particip|cooperat|co-operat|take part",),
            "TLPT named": (r"\bTLPT\b|threat[- ]led",),
        },
        core="TLPT named",
        downgrades={"participation is discretionary": r"sole discretion|not (be )?obliged|no obligation|may (decline|refuse)|reasonabl\w* (cooperat|co-operat|particip)"},
        notes={"participation carries fees": COST_TERMS},
    ),
    Requirement(
        "3e", "30(3)(e)", "Unrestricted access, inspection & audit rights", "critical",
        "the right to monitor, on an ongoing basis, the ICT third-party service provider's performance, which entails "
        "the following: (i) unrestricted rights of access, inspection and audit by the financial entity, or an "
        "appointed third party, and by the competent authority, and the right to take copies of relevant documentation "
        "on-site if they are critical to the operations of the ICT third-party service provider, the effective "
        "exercise of which is not impeded or limited by other contractual arrangements or implementation policies; "
        "(ii) the right to agree on alternative assurance levels if other clients' rights are affected; (iii) the "
        "obligation of the ICT third-party service provider to fully cooperate during the onsite inspections and "
        "audits performed by the competent authorities, the Lead Overseer, financial entity or an appointed third "
        "party; and (iv) the obligation to provide details on the scope, procedures to be followed and frequency of "
        "such inspections and audits",
        anchor=r"audit|inspect",
        elements={
            "audit/inspection by the firm or its appointee": (r"audit|inspect",),
            "by competent authority": (r"audit|inspect", r"competent authorit|supervisory authorit|regulators?\b|lead overseer"),
            "on-site access / copies": (r"on-?site|premises|cop(y|ies)",),
            "alternative assurance": (r"alternative assurance|pooled audit|certificat|SOC ?[12]|ISO ?27001|third[- ]party (audit|report)|audit reports?",),
            "scope, procedures and frequency": (r"\bscope\b|frequency|procedures?",),
        },
        downgrades={"audit frequency capped": r"(once|one time) (per|in any|every|a) (calendar |contract )?(year|twelve|12)|no more than once|not more than once|limited to once",
                    "reports in lieu of on-site audit": r"in lieu of|instead of (an? )?(on-?site )?audit|satisf\w+ (by|through) (providing|the provision of)",
                    "access is conditional": r"approved by|subject to (the )?(provider'?s |supplier'?s )?(prior )?approval|may request to (access|audit|inspect)"
                                             r"|to the extent necessary for the provision"},
        notes={"audit costs fall on the firm": COST_TERMS},
    ),
    Requirement(
        "3f", "30(3)(f)", "Exit strategy with mandatory transition period", "critical",
        "exit strategies, in particular the establishment of a mandatory adequate transition period: (i) during which "
        "the ICT third-party service provider will continue providing the respective functions, or ICT services, with "
        "a view to reducing the risk of disruption at the financial entity or to ensure its effective resolution and "
        "restructuring; (ii) allowing the financial entity to migrate to another ICT third-party service provider or "
        "change to in-house solutions consistent with the complexity of the service provided",
        anchor=r"\bexit|transition|migrat|continuity after termination|extend\w* .{0,60}(month|term)\b",
        elements={
            "transition period": (r"transition(al)? (period|assistance|services)|exit (period|plan|strateg|assistance)",),
            "services continue during transition": (r"continu\w* (to )?(provi|perform|make available|suppl)|continued (provision|access|use|supply)"
                                                    r"|extend\w* (the )?(term|online services|service)",),
            "migration to new provider / in-house": (r"migrat|(another|alternative|new) (ict )?(third[- ]party )?(service )?(provider|supplier|solution)|in-?house|successor|replacement",),
            "duration stated": (r"\d+\s*\)?\s*(calendar )?(months?|days|weeks)|(twelve|six|three|nine|eighteen|thirty|ninety|sixty) (\(\d+\) )?(calendar )?(months?|days)",),
        },
        downgrades={"transition is not committed": r"good faith negotiat|(?<!extensions )(?<!extension )to be agreed|as may be agreed|no obligation to (provide|facilitate)"
                                                  r"|enter (into )?(good faith )?negotiations|subject to (the parties'? )?(mutual )?agreement"},
        notes={"transition is chargeable": COST_TERMS},
    ),
]

BY_ID = {r.id: r for r in REQUIREMENTS}
