from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "monetization"

urlpatterns = [
    path("pricing/", views.pricing, name="pricing"),
    path("pricing/checkout/<slug:code>/", views.checkout, name="checkout"),
    path("pricing/free/", views.activate_free, name="activate_free"),
    path("pricing/checkout/success/", views.checkout_success, name="checkout_success"),
    path("pricing/checkout/cancel/", views.checkout_cancel, name="checkout_cancel"),
    path("pricing/webhook/stripe/", views.stripe_webhook, name="stripe_webhook"),
    path("paywall/", views.paywall, name="paywall"),
    path("ad/request/", views.ad_request, name="ad_request"),
    path("ad/complete/", views.ad_complete, name="ad_complete"),
    path("ad/postback/", views.ad_postback, name="ad_postback"),
    path("account/", views.account, name="account"),
    path("account/cancel/", views.cancel_subscription, name="cancel_subscription"),
    path("account/billing/", views.billing_portal, name="billing_portal"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="monetization/password_reset_form.html",
            email_template_name="monetization/password_reset_email.txt",
            subject_template_name="monetization/password_reset_subject.txt",
            success_url=reverse_lazy("monetization:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="monetization/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="monetization/password_reset_confirm.html",
            success_url=reverse_lazy("monetization:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="monetization/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    path("api/status/", views.api_status, name="api_status"),
]
