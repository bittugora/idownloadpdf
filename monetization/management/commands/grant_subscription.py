"""Grant or extend a plan manually (bank transfer, promo, support comp)."""

from django.core.management.base import BaseCommand, CommandError

from monetization import services
from monetization.models import Plan, Subscription


class Command(BaseCommand):
    help = "Activate a subscription for an email without a card payment."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("plan", help="Plan code, e.g. starter-30 or plus-60")
        parser.add_argument("--months", type=int, default=None, help="Defaults to the plan period (1 or 3 months).")
        parser.add_argument(
            "--provider",
            default="manual",
            choices=[c[0] for c in Subscription.Provider.choices],
        )

    def handle(self, *args, **options):
        plan_code = options["plan"]
        if not Plan.objects.filter(code=plan_code).exists():
            raise CommandError(f"Plan '{plan_code}' does not exist. Run seed_plans first.")
        plan = Plan.objects.get(code=plan_code)
        months = max(1, options["months"] or plan.billing_months)
        sub = services.activate_subscription(
            _user_for(options["email"]),
            plan,
            provider=options["provider"],
            months=months,
        )
        until = (
            sub.current_period_end.strftime("%Y-%m-%d")
            if sub.current_period_end
            else "no expiry"
        )
        self.stdout.write(
            self.style.SUCCESS(f"{sub.user.email}: {sub.plan.name} active until {until}.")
        )


def _user_for(email: str):
    from django.contrib.auth import get_user_model

    User = get_user_model()
    user, created = User.objects.get_or_create(
        username=email, defaults={"email": email, "is_active": True}
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    return user
