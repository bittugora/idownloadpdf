"""Create/update the five OpenLovePDF plans.

Rules (product decision):
  Free            $0     0 included uses/day, ad unlocks only
  Starter         $0.25  30 tool uses/day, monthly
  Plus            $0.50  60 tool uses/day, monthly
  Pro             $0.75  90 tool uses/day, monthly
  3-Month Pass    $1.00  100 tool uses/day, one payment for 3 months

"Tool use" means one conversion run, regardless of how many files are uploaded
to it. One ad also unlocks one tool use.

Legacy ``tier-*`` plans are deactivated (not deleted) so existing subscribers
and payment history remain intact.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from monetization.models import Plan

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


class Command(BaseCommand):
    help = "Seed the five OpenLovePDF plans (free, $0.25/30, $0.50/60, $0.75/90, $1/100 for 3 months)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--keep-legacy",
            action="store_true",
            help="Do not deactivate old tier-* plans.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        created = updated = 0
        active_codes = []
        for entry in PLANS:
            defaults = dict(entry)
            code = defaults.pop("code")
            defaults["is_active"] = True
            defaults["annual_price_cents"] = 0
            _, was_created = Plan.objects.update_or_create(code=code, defaults=defaults)
            created += int(was_created)
            updated += int(not was_created)
            active_codes.append(code)

        deactivated = 0
        if not options["keep_legacy"]:
            deactivated = (
                Plan.objects.exclude(code__in=active_codes)
                .filter(is_active=True)
                .update(is_active=False)
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Plans: {created} created, {updated} updated, "
                f"{deactivated} legacy plan(s) deactivated."
            )
        )
