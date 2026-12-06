"""Seed the five current plans and deactivate legacy tiers."""

from django.db import migrations

PLANS = [
    {
        "code": "free",
        "name": "Free",
        "tagline": "Ad-supported access · one ad unlocks one tool use",
        "price_cents": 0,
        "daily_file_limit": 0,
        "billing_months": 1,
        "is_featured": False,
        "sort_order": 0,
        "features": [
            "No subscription required",
            "One short ad unlocks one conversion",
            "All PDF, Office, image and Markdown tools",
            "Files auto-deleted within 60 minutes",
        ],
    },
    {
        "code": "starter-30",
        "name": "Starter",
        "tagline": "30 tool uses per day · $0.25/month",
        "price_cents": 25,
        "daily_file_limit": 30,
        "billing_months": 1,
        "is_featured": False,
        "sort_order": 1,
        "features": [
            "30 tool uses every day",
            "Each conversion counts once, however many files",
            "No ads before conversions",
            "All tools and batch uploads",
        ],
    },
    {
        "code": "plus-60",
        "name": "Plus",
        "tagline": "60 tool uses per day · $0.50/month",
        "price_cents": 50,
        "daily_file_limit": 60,
        "billing_months": 1,
        "is_featured": True,
        "sort_order": 2,
        "features": [
            "60 tool uses every day",
            "Each conversion counts once, however many files",
            "No ads before conversions",
            "Priority processing",
        ],
    },
    {
        "code": "pro-90",
        "name": "Pro",
        "tagline": "90 tool uses per day · $0.75/month",
        "price_cents": 75,
        "daily_file_limit": 90,
        "billing_months": 1,
        "is_featured": False,
        "sort_order": 3,
        "features": [
            "90 tool uses every day",
            "Each conversion counts once, however many files",
            "No ads before conversions",
            "Priority processing",
        ],
    },
    {
        "code": "pass-100",
        "name": "3-Month Pass",
        "tagline": "100 tool uses per day · $1 for 3 months",
        "price_cents": 100,
        "daily_file_limit": 100,
        "billing_months": 3,
        "is_featured": False,
        "sort_order": 4,
        "features": [
            "100 tool uses every day",
            "One $1 payment covers 3 months",
            "Each conversion counts once, however many files",
            "No ads, priority processing",
        ],
    },
]


def seed(apps, schema_editor):
    Plan = apps.get_model("monetization", "Plan")
    codes = []
    for entry in PLANS:
        data = dict(entry)
        code = data.pop("code")
        data["is_active"] = True
        data["annual_price_cents"] = 0
        Plan.objects.update_or_create(code=code, defaults=data)
        codes.append(code)
    Plan.objects.exclude(code__in=codes).filter(is_active=True).update(is_active=False)


def unseed(apps, schema_editor):
    Plan = apps.get_model("monetization", "Plan")
    Plan.objects.filter(code__in=[p["code"] for p in PLANS]).update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [("monetization", "0002_adchallenge_required_seconds_plan_billing_months_and_more")]
    operations = [migrations.RunPython(seed, unseed)]
