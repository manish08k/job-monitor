"""
storage/company_registry.py – Pre-loaded company data and DB seeding.
Single source of truth for all known companies + their ATS types.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from storage.models import ATSType, CompanyCategory

SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(name: str) -> str:
    return SLUG_RE.sub("-", name.lower()).strip("-")


@dataclass
class CompanySeed:
    name: str
    category: CompanyCategory
    ats_type: ATSType = ATSType.UNKNOWN
    ats_identifier: str = ""          # board token / lever slug / etc.
    careers_url: str = ""
    website: str = ""
    source: str = "manual"

    @property
    def slug(self) -> str:
        return slugify(self.name)


# ─────────────────────────────────────────────────────────────────────────────
# SEED DATA
# ─────────────────────────────────────────────────────────────────────────────

SEED_COMPANIES: list[CompanySeed] = [

    # ── Big Tech ─────────────────────────────────────────────────────────────
    CompanySeed("Google",     CompanyCategory.BIG_TECH, ATSType.DIRECT_API,  careers_url="https://careers.google.com", website="google.com"),
    CompanySeed("Microsoft",  CompanyCategory.BIG_TECH, ATSType.DIRECT_API,  careers_url="https://careers.microsoft.com", website="microsoft.com"),
    CompanySeed("Amazon",     CompanyCategory.BIG_TECH, ATSType.DIRECT_API,  careers_url="https://www.amazon.jobs", website="amazon.com"),
    CompanySeed("Meta",       CompanyCategory.BIG_TECH, ATSType.DIRECT_API,  careers_url="https://www.metacareers.com", website="meta.com"),
    CompanySeed("Apple",      CompanyCategory.BIG_TECH, ATSType.DIRECT_API,  careers_url="https://jobs.apple.com", website="apple.com"),
    CompanySeed("Netflix",    CompanyCategory.BIG_TECH, ATSType.LEVER,       ats_identifier="netflix", website="netflix.com"),
    CompanySeed("NVIDIA",     CompanyCategory.BIG_TECH, ATSType.GREENHOUSE,  ats_identifier="nvidia", website="nvidia.com"),
    CompanySeed("Adobe",      CompanyCategory.BIG_TECH, ATSType.WORKDAY,     ats_identifier="adobe", website="adobe.com"),
    CompanySeed("Salesforce", CompanyCategory.BIG_TECH, ATSType.WORKDAY,     ats_identifier="salesforce", website="salesforce.com"),
    CompanySeed("Uber",       CompanyCategory.BIG_TECH, ATSType.GREENHOUSE,  ats_identifier="uber", website="uber.com"),
    CompanySeed("Airbnb",     CompanyCategory.BIG_TECH, ATSType.GREENHOUSE,  ats_identifier="airbnb", website="airbnb.com"),
    CompanySeed("LinkedIn",   CompanyCategory.BIG_TECH, ATSType.DIRECT_API,  careers_url="https://careers.linkedin.com", website="linkedin.com"),
    CompanySeed("Intel",      CompanyCategory.BIG_TECH, ATSType.WORKDAY,     ats_identifier="intel", website="intel.com"),
    CompanySeed("AMD",        CompanyCategory.BIG_TECH, ATSType.WORKDAY,     ats_identifier="amd", website="amd.com"),

    # ── AI Companies ─────────────────────────────────────────────────────────
    CompanySeed("OpenAI",        CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="openai", website="openai.com"),
    CompanySeed("Anthropic",     CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="anthropic", website="anthropic.com"),
    CompanySeed("xAI",           CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="xai", careers_url="https://x.ai/careers", website="x.ai"),
    CompanySeed("Databricks",    CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="databricks", website="databricks.com"),
    CompanySeed("Scale AI",      CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="scaleai", website="scale.com"),
    CompanySeed("Perplexity",    CompanyCategory.AI, ATSType.LEVER,       ats_identifier="perplexity", website="perplexity.ai"),
    CompanySeed("Mistral AI",    CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="mistral", website="mistral.ai"),
    CompanySeed("Cohere",        CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="cohere", website="cohere.com"),
    CompanySeed("Hugging Face",  CompanyCategory.AI, ATSType.GREENHOUSE,  ats_identifier="huggingface", website="huggingface.co"),
    CompanySeed("Runway",        CompanyCategory.AI, ATSType.ASHBY,       ats_identifier="runwayml", website="runwayml.com"),
    CompanySeed("Character.AI",  CompanyCategory.AI, ATSType.ASHBY,       ats_identifier="character", website="character.ai"),
    CompanySeed("ElevenLabs",    CompanyCategory.AI, ATSType.ASHBY,       ats_identifier="elevenlabs", website="elevenlabs.io"),
    CompanySeed("Midjourney",    CompanyCategory.AI, ATSType.ASHBY,       ats_identifier="midjourney", website="midjourney.com"),

    # ── Quant Firms ───────────────────────────────────────────────────────────
    CompanySeed("Jane Street",           CompanyCategory.QUANT, ATSType.DIRECT_API,  careers_url="https://www.janestreet.com/join-jane-street/open-roles/", website="janestreet.com"),
    CompanySeed("Citadel",               CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="citadel", website="citadel.com"),
    CompanySeed("Hudson River Trading",  CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="hudsonrivertrading", website="hudson-trading.com"),
    CompanySeed("Jump Trading",          CompanyCategory.QUANT, ATSType.LEVER,       ats_identifier="jumptrading", website="jumptrading.com"),
    CompanySeed("DRW",                   CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="drw", website="drw.com"),
    CompanySeed("Optiver",               CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="optiver", website="optiver.com"),
    CompanySeed("IMC Trading",           CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="imc", website="imc.com"),
    CompanySeed("Two Sigma",             CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="twosigma", website="twosigma.com"),
    CompanySeed("Akuna Capital",         CompanyCategory.QUANT, ATSType.GREENHOUSE,  ats_identifier="akunacapital", website="akunacapital.com"),
    CompanySeed("SIG",                   CompanyCategory.QUANT, ATSType.UNKNOWN,     careers_url="https://sig.com/careers/", website="sig.com"),

    # ── Cybersecurity ─────────────────────────────────────────────────────────
    CompanySeed("CrowdStrike",        CompanyCategory.CYBERSECURITY, ATSType.WORKDAY,    ats_identifier="crowdstrike", website="crowdstrike.com"),
    CompanySeed("Palo Alto Networks", CompanyCategory.CYBERSECURITY, ATSType.WORKDAY,    ats_identifier="paloaltonetworks", website="paloaltonetworks.com"),
    CompanySeed("SentinelOne",        CompanyCategory.CYBERSECURITY, ATSType.GREENHOUSE, ats_identifier="sentinelone", website="sentinelone.com"),
    CompanySeed("Wiz",                CompanyCategory.CYBERSECURITY, ATSType.GREENHOUSE, ats_identifier="wiz-security", website="wiz.io"),
    CompanySeed("Zscaler",            CompanyCategory.CYBERSECURITY, ATSType.WORKDAY,    ats_identifier="zscaler", website="zscaler.com"),
    CompanySeed("Cloudflare",         CompanyCategory.CYBERSECURITY, ATSType.GREENHOUSE, ats_identifier="cloudflare", website="cloudflare.com"),

    # ── Cloud / Data Infrastructure ───────────────────────────────────────────
    CompanySeed("Snowflake",   CompanyCategory.CLOUD, ATSType.WORKDAY,    ats_identifier="snowflake", website="snowflake.com"),
    CompanySeed("Datadog",     CompanyCategory.CLOUD, ATSType.GREENHOUSE, ats_identifier="datadog", website="datadoghq.com"),
    CompanySeed("MongoDB",     CompanyCategory.CLOUD, ATSType.GREENHOUSE, ats_identifier="mongodb", website="mongodb.com"),
    CompanySeed("Confluent",   CompanyCategory.CLOUD, ATSType.GREENHOUSE, ats_identifier="confluent", website="confluent.io"),
    CompanySeed("HashiCorp",   CompanyCategory.CLOUD, ATSType.GREENHOUSE, ats_identifier="hashicorp", website="hashicorp.com"),

    # ── Semiconductor ─────────────────────────────────────────────────────────
    CompanySeed("Qualcomm",   CompanyCategory.SEMICONDUCTOR, ATSType.WORKDAY, ats_identifier="qualcomm", website="qualcomm.com"),
    CompanySeed("Broadcom",   CompanyCategory.SEMICONDUCTOR, ATSType.WORKDAY, ats_identifier="broadcom", website="broadcom.com"),
    CompanySeed("Texas Instruments", CompanyCategory.SEMICONDUCTOR, ATSType.WORKDAY, ats_identifier="texasinstruments", website="ti.com"),
    CompanySeed("Arm",        CompanyCategory.SEMICONDUCTOR, ATSType.WORKDAY, ats_identifier="arm", website="arm.com"),
]
