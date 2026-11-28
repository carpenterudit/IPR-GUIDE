"""Curated educational Learn IPR catalog referencing official IP India & WIPO guidance."""

from __future__ import annotations

from typing import Any

LEARN_IPR_DISCLAIMER = (
    "Educational Overview Only: Materials in Learn IPR summarize publicly documented "
    "concepts for introductory learning and research preparation. They do NOT constitute "
    "legal advice or formal statutory interpretation. Always consult official publications "
    "from IP India / CGPDTM, WIPO, or a registered patent/IP professional for binding legal guidance."
)

CURATED_LEARNING_TOPICS: list[dict[str, Any]] = [
    {
        "slug": "introduction-to-intellectual-property-rights",
        "title": "Introduction to Intellectual Property Rights (IPR)",
        "category": "IP Foundations",
        "level": "beginner",
        "estimated_read_minutes": 5,
        "sort_order": 1,
        "summary": (
            "Understand what intellectual property is, why legal protection frameworks exist for "
            "innovations and creative works, and how territorial rights differ across categories."
        ),
        "content_sections": [
            {
                "heading": "What Is Intellectual Property?",
                "body": (
                    "Intellectual Property (IP) refers to creations of the mind—such as inventions, "
                    "literary and artistic works, designs, and commercial symbols or names. IP systems "
                    "grant defined, time-limited rights designed to balance creator incentives with public disclosure."
                ),
                "key_points": [
                    "IP rights are generally territorial, meaning protection applies within the granting jurisdiction.",
                    "Different asset types fall under distinct legal regimes (patents, trademarks, copyright, designs, GIs, trade secrets).",
                    "Early public disclosure before filing can affect patent eligibility in many jurisdictions.",
                ],
            },
            {
                "heading": "Why Preliminary Research Matters",
                "body": (
                    "Before approaching a registered patent agent or attorney, inventors and students benefit from "
                    "organizing technical features, checking existing public disclosures, and selecting the appropriate protection route."
                ),
                "key_points": [
                    "Technical research clarifies what has already been published globally.",
                    "A single product can involve multiple IP types simultaneously (e.g., patented mechanism + trademarked name + copyrighted firmware).",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "WIPO — What is Intellectual Property?",
                "url": "https://www.wipo.int/about-ip/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "Office of the Controller General of Patents, Designs & Trade Marks (CGPDTM / IP India)",
                "url": "https://ipindia.gov.in/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patents", "trademarks", "copyright"],
    },
    {
        "slug": "patents",
        "title": "Patents: Protecting Technical Inventions",
        "category": "Patents & Protection",
        "level": "beginner",
        "estimated_read_minutes": 6,
        "sort_order": 2,
        "summary": (
            "Learn how patents protect functional products and processes, the three foundational "
            "technical criteria (novelty, inventive step, industrial applicability), and disclosure obligations."
        ),
        "content_sections": [
            {
                "heading": "Core Purpose of a Patent",
                "body": (
                    "A patent grants an exclusive right for a technical invention—a product or a process "
                    "providing a new way of doing something or offering a technical solution to a problem—in "
                    "exchange for detailed public technical disclosure."
                ),
                "key_points": [
                    "Commonly assessed criteria include novelty, inventive step (non-obviousness), and industrial applicability.",
                    "Statutory exclusions vary by national law (e.g., abstract discoveries or mathematical methods alone).",
                    "Only an official patent office or qualified legal professional can determine patentability.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "IP India — Patents Portal & Manual Overview",
                "url": "https://ipindia.gov.in/patents.htm",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "WIPO — Patents Overview",
                "url": "https://www.wipo.int/patents/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patent-application-process", "prior-art-research", "patent-documentation-basics"],
    },
    {
        "slug": "trademarks",
        "title": "Trademarks: Brand Names, Logos & Source Identity",
        "category": "Other IP Rights",
        "level": "beginner",
        "estimated_read_minutes": 4,
        "sort_order": 3,
        "summary": (
            "Explore how trademarks distinguish goods and services in commerce, classification classes, "
            "and why brand identity protection differs from technical invention protection."
        ),
        "content_sections": [
            {
                "heading": "Distinctive Brand Identifiers",
                "body": (
                    "A trademark is a sign capable of distinguishing the goods or services of one enterprise "
                    "from those of other enterprises—including words, logos, numerals, packaging shapes, or combinations."
                ),
                "key_points": [
                    "Marks are typically examined against Nice Classification goods/services classes.",
                    "Descriptive or generic terms are generally harder to protect than coined or arbitrary marks.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "IP India — Trade Marks Portal",
                "url": "https://ipindia.gov.in/trade-marks.htm",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "WIPO — Trademarks",
                "url": "https://www.wipo.int/trademarks/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["introduction-to-intellectual-property-rights", "industrial-designs"],
    },
    {
        "slug": "copyright",
        "title": "Copyright: Protecting Original Expression & Software Code",
        "category": "Other IP Rights",
        "level": "beginner",
        "estimated_read_minutes": 5,
        "sort_order": 4,
        "summary": (
            "Understand how copyright protects literal source code, written documentation, diagrams, and "
            "media expression—without protecting underlying abstract technical ideas."
        ),
        "content_sections": [
            {
                "heading": "Expression vs. Technical Idea",
                "body": (
                    "Copyright covers literary, dramatic, musical, artistic works, and computer programs as "
                    "written expression. Crucially, copyright protects the specific expression rather than the functional method or concept."
                ),
                "key_points": [
                    "Software source code and user manuals are commonly protected as literary works under copyright.",
                    "Underlying functional algorithms or hardware mechanisms require evaluation under patent or trade secret regimes.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "Copyright Office India (DPIIT / IP India)",
                "url": "https://copyright.gov.in/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "WIPO — Copyright",
                "url": "https://www.wipo.int/copyright/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patents", "trade-secrets"],
    },
    {
        "slug": "industrial-designs",
        "title": "Industrial Designs: Aesthetic & Ornamental Appearance",
        "category": "Other IP Rights",
        "level": "beginner",
        "estimated_read_minutes": 4,
        "sort_order": 5,
        "summary": (
            "Distinguish ornamental surface features, shape, and visual appearance protected by Industrial Designs "
            "from technical utility protected by Patents."
        ),
        "content_sections": [
            {
                "heading": "Ornamental Visual Features",
                "body": (
                    "Industrial Design protection focuses on the visual, ornamental, or aesthetic aspect of an article—"
                    "its 3D shape, configuration, pattern, or ornamentation—judged visually rather than by functional operation."
                ),
                "key_points": [
                    "Purely functional features dictated solely by mechanical function are typically addressed by patents rather than designs.",
                    "Clear multi-view drawings or photographs are central to design filings.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "IP India — Designs Portal",
                "url": "https://ipindia.gov.in/designs.htm",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "WIPO — Industrial Designs",
                "url": "https://www.wipo.int/designs/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patents", "trademarks"],
    },
    {
        "slug": "geographical-indications",
        "title": "Geographical Indications (GI): Origin-Linked Goods",
        "category": "Other IP Rights",
        "level": "intermediate",
        "estimated_read_minutes": 4,
        "sort_order": 6,
        "summary": (
            "Learn how Geographical Indications identify agricultural, natural, or manufactured products "
            "whose qualities or reputation stem from a specific geographical region."
        ),
        "content_sections": [
            {
                "heading": "Collective Origin Protection",
                "body": (
                    "A Geographical Indication (GI) identifies goods originating in a specific territory or locality "
                    "where a given quality, reputation, or characteristic is essentially attributable to that geographical origin."
                ),
                "key_points": [
                    "GIs protect collective regional heritage and producer groups rather than a single private inventor.",
                    "Authorized producers within the region must adhere to documented quality/origin specifications.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "IP India — Geographical Indications Portal",
                "url": "https://ipindia.gov.in/geographical-indications.htm",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "WIPO — Geographical Indications",
                "url": "https://www.wipo.int/geo_indications/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["trademarks", "introduction-to-intellectual-property-rights"],
    },
    {
        "slug": "trade-secrets",
        "title": "Trade Secrets: Confidentiality & Know-How",
        "category": "Patents & Protection",
        "level": "intermediate",
        "estimated_read_minutes": 5,
        "sort_order": 7,
        "summary": (
            "Compare keeping commercially valuable know-how confidential as a Trade Secret versus publishing "
            "technical details in a patent application."
        ),
        "content_sections": [
            {
                "heading": "Secrecy vs. Public Patent Disclosure",
                "body": (
                    "Trade secrets protect confidential business or technical information (such as manufacturing tuning, "
                    "recipes, or internal calibration datasets) that holds commercial value because it is kept secret and "
                    "subject to reasonable confidentiality safeguards."
                ),
                "key_points": [
                    "Introductory Educational Guidance: Trade secret protection generally relies on contracts (NDAs), access controls, and confidentiality policies rather than public registration.",
                    "Once information is independently reverse-engineered or publicly disclosed, secrecy protection is generally lost.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "WIPO — Trade Secrets",
                "url": "https://www.wipo.int/tradesecrets/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patents", "common-ipr-mistakes"],
    },
    {
        "slug": "patent-application-process",
        "title": "Patent Application Process Overview",
        "category": "Patent Process & Search",
        "level": "intermediate",
        "estimated_read_minutes": 7,
        "sort_order": 8,
        "summary": (
            "Follow the typical lifecycle from invention disclosure and provisional/complete specification filing "
            "to publication, substantive examination, office action responses, and grant."
        ),
        "content_sections": [
            {
                "heading": "Key Procedural Stages",
                "body": (
                    "While timelines and fee structures vary by jurisdiction and must be verified against official "
                    "patent office schedules, patent prosecution commonly progresses from filing (provisional or complete specification), "
                    "to statutory publication, request for examination, office action responses, and grant or refusal."
                ),
                "key_points": [
                    "Priority date is typically established at the earliest valid filing describing the invention clearly.",
                    "Provisional filings are often used to establish an early date while completing experimental validation before filing a complete specification.",
                    "Check official IP India or PCT (WIPO) rules and consult a registered patent agent for binding statutory deadlines.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "IP India — Patent Filing & Prosecution Overview",
                "url": "https://ipindia.gov.in/patents.htm",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "WIPO — Patent Cooperation Treaty (PCT)",
                "url": "https://www.wipo.int/pct/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patent-documentation-basics", "prior-art-research", "common-ipr-mistakes"],
    },
    {
        "slug": "patent-search-basics",
        "title": "Patent & Literature Search Basics",
        "category": "Patent Process & Search",
        "level": "beginner",
        "estimated_read_minutes": 6,
        "sort_order": 9,
        "summary": (
            "Learn how to combine keywords, synonyms, technical problem/effect terms, and classification concepts "
            "to search public patent and scholarly databases effectively."
        ),
        "content_sections": [
            {
                "heading": "Why Keyword-Only Searches Miss Prior Art",
                "body": (
                    "Different inventors and researchers often describe identical mechanisms using varied terminology "
                    "(e.g., 'capacitive transducer' vs 'dielectric moisture probe'). Effective preliminary searches expand synonyms, "
                    "separate core components from applications, and inspect both patents and academic publications."
                ),
                "key_points": [
                    "Start by listing atomic technical features and the underlying problem solved.",
                    "Combine exact technical phrases with broader functional synonyms and Boolean operators.",
                    "Review classification schemes such as Cooperative Patent Classification (CPC) or IPC when available.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "WIPO — Guide to Using Patent Information / PATENTSCOPE",
                "url": "https://www.wipo.int/patentscope/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
            {
                "source_title": "IP India — InPASS Public Patent Search",
                "url": "https://iprsearch.ipindia.gov.in/PublicSearch",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["prior-art-research", "patent-documentation-basics"],
    },
    {
        "slug": "patent-documentation-basics",
        "title": "Patent Documentation Basics: Turning Ideas Into Enablement",
        "category": "Documentation & Research",
        "level": "intermediate",
        "estimated_read_minutes": 7,
        "sort_order": 10,
        "summary": (
            "Structure your invention disclosure clearly with technical background, problem/solution framing, "
            "component interactions, embodiments, parameters, and architecture notes."
        ),
        "content_sections": [
            {
                "heading": "Preparing Strong Technical Disclosures",
                "body": (
                    "Introductory Educational Guidance: Clear invention documentation helps both prior-art researchers and "
                    "patent professionals understand how an invention operates in practice rather than merely stating desired results."
                ),
                "key_points": [
                    "Describe concrete mechanisms, structural couplings, and step-by-step workflows rather than marketing claims.",
                    "Include at least one detailed working embodiment with operating ranges, materials, or algorithmic logic.",
                    "Distinguish known background technology clearly from your newly introduced technical contribution.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "WIPO — Patent Drafting Manual",
                "url": "https://www.wipo.int/publications/en/details.jsp?id=4567",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["common-ipr-mistakes", "patent-application-process", "prior-art-research"],
    },
    {
        "slug": "prior-art-research",
        "title": "Prior-Art Research & Evidence Organization",
        "category": "Documentation & Research",
        "level": "advanced",
        "estimated_read_minutes": 7,
        "sort_order": 11,
        "summary": (
            "Interpret overlapping features, non-patent literature (OpenAlex/Crossref/arXiv), differences, and "
            "limitations when organizing research dossiers for attorney review."
        ),
        "content_sections": [
            {
                "heading": "Evaluating Technical Overlap Without Jumping to Legal Conclusions",
                "body": (
                    "Prior art spans any relevant public technical disclosure worldwide—including granted patents, published "
                    "applications, journal papers, preprints, theses, and product manuals. Finding related references is normal "
                    "and helps sharpen technical differentiation."
                ),
                "key_points": [
                    "Track exact bibliographic identifiers (DOI, patent number, publication date, URL) for traceability.",
                    "Map feature-by-feature overlap and differences objectively; algorithmic similarity scores never equal legal determinations.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "WIPO — Guide to Technology and Innovation Support Centers (TISC)",
                "url": "https://www.wipo.int/tisc/en/",
                "last_reviewed": "2026-01",
                "verification_status": "official_guidance",
            },
        ],
        "related_topic_slugs": ["patent-search-basics", "patent-documentation-basics"],
    },
    {
        "slug": "common-ipr-mistakes",
        "title": "Common Early-Stage IPR Mistakes to Avoid",
        "category": "Documentation & Research",
        "level": "beginner",
        "estimated_read_minutes": 5,
        "sort_order": 12,
        "summary": (
            "Recognize frequent pitfalls such as premature public disclosure, vague technical descriptions, "
            "skipping non-patent literature, and treating automated AI scores as legal advice."
        ),
        "content_sections": [
            {
                "heading": "Frequent Pitfalls for Students, Researchers & Startups",
                "body": (
                    "Introductory Educational Guidance: Many early-stage teams inadvertently complicate later IP protection "
                    "by publishing papers, pitching technical secrets publicly without NDAs, or assuming an empty keyword query guarantees novelty."
                ),
                "key_points": [
                    "Avoid publishing detailed working mechanisms at conferences or online repositories before evaluating filing strategy.",
                    "Do not mistake an algorithmic similarity percentage or chatbot output for formal patentability clearance.",
                    "Document co-inventor contributions and institutional/grant policies early.",
                ],
            },
        ],
        "authoritative_sources": [
            {
                "source_title": "IP India — IPR Awareness & Guidelines",
                "url": "https://ipindia.gov.in/",
                "last_reviewed": "2026-01",
                "verification_status": "introductory_educational",
            },
        ],
        "related_topic_slugs": ["patents", "trade-secrets", "patent-documentation-basics"],
    },
]
