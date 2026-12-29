"""Shared spend catalog: categories, canonical vendors, policy limits, keywords.

Single source of truth used by the generator, the policy engine and the
classification backends, so every layer is working from the same policy book.
"""

from typing import TypedDict


class Category(TypedDict):
    vendors: list[str]
    limit: float
    median_amount: float
    keywords: list[str]


CATEGORIES: dict[str, Category] = {
    "Software & SaaS": {
        "vendors": [
            "Salesforce",
            "Slack Technologies",
            "Zoom Video",
            "Adobe",
            "Atlassian",
            "GitHub Inc",
            "Notion Labs",
            "Datadog",
        ],
        "limit": 5000.0,
        "median_amount": 850.0,
        "keywords": ["subscription", "license", "seats", "software", "saas", "platform"],
    },
    "Cloud & Hosting": {
        "vendors": ["Amazon Web Services", "Microsoft Azure", "Google Cloud", "Cloudflare"],
        "limit": 10000.0,
        "median_amount": 2400.0,
        "keywords": ["cloud", "hosting", "compute", "storage", "bandwidth"],
    },
    "Travel - Airfare": {
        "vendors": ["Delta Air Lines", "United Airlines", "American Airlines", "JetBlue"],
        "limit": 1500.0,
        "median_amount": 420.0,
        "keywords": ["flight", "airfare", "ticket", "airline"],
    },
    "Travel - Lodging": {
        "vendors": ["Marriott Hotels", "Hilton Hotels", "Hyatt Hotels", "Airbnb"],
        "limit": 1200.0,
        "median_amount": 310.0,
        "keywords": ["hotel", "lodging", "room", "stay"],
    },
    "Meals & Catering": {
        "vendors": ["Sweetgreen", "Chipotle", "DoorDash", "Corner Deli"],
        "limit": 500.0,
        "median_amount": 85.0,
        "keywords": ["lunch", "catering", "meals", "dinner", "coffee"],
    },
    "Office Supplies": {
        "vendors": ["Staples", "Amazon Business", "Uline"],
        "limit": 1000.0,
        "median_amount": 140.0,
        "keywords": ["paper", "toner", "supplies", "chairs", "notebooks"],
    },
    "Professional Services": {
        "vendors": ["Deloitte", "Baker & Co Legal", "Apex Consulting"],
        "limit": 15000.0,
        "median_amount": 5200.0,
        "keywords": ["consulting", "legal", "advisory", "audit", "retainer"],
    },
    "Marketing": {
        "vendors": ["Meta Platforms", "Google Ads", "LinkedIn", "HubSpot"],
        "limit": 8000.0,
        "median_amount": 1900.0,
        "keywords": ["ads", "campaign", "marketing", "sponsorship", "media"],
    },
    "Hardware & IT Equipment": {
        "vendors": ["Apple", "Dell Technologies", "Lenovo", "CDW"],
        "limit": 5000.0,
        "median_amount": 1150.0,
        "keywords": ["laptop", "monitor", "hardware", "keyboard", "dock"],
    },
    "Shipping & Logistics": {
        "vendors": ["FedEx", "UPS", "DHL Express"],
        "limit": 2000.0,
        "median_amount": 160.0,
        "keywords": ["shipping", "freight", "courier", "delivery", "postage"],
    },
}

# Vendors with no canonical category: the same name sells several kinds of
# things, so a vendor-only lookup cannot classify them. These are the
# "hard" cases the router escalates to the strong tier.
AMBIGUOUS_VENDORS = ["Global Services LLC", "Prime Solutions Inc", "City Office Mart"]

GENERIC_DESCRIPTIONS = [
    "services rendered",
    "monthly charge",
    "payment",
    "miscellaneous",
    "general services",
    "invoice payment",
]

VENDOR_TO_CATEGORY = {
    vendor: category for category, spec in CATEGORIES.items() for vendor in spec["vendors"]
}

RECEIPT_REQUIRED_ABOVE = 75.0

DEPARTMENTS = [
    "Engineering",
    "Sales",
    "Marketing",
    "Finance",
    "Operations",
    "People",
    "Customer Success",
    "Product",
]

APPROVAL_STEPS = ["manager", "finance", "procurement", "vp"]
