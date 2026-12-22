from django.urls import path

from . import views

app_name = "studio"

urlpatterns = [
    path("studio/compress/", views.compress_studio, name="compress"),
    path("studio/redact/", views.redact_studio, name="redact"),
    path("studio/generators/", views.generators_studio, name="generators"),
    path("studio/bills/", views.bills_studio, name="bills"),
    path("studio/guides/", views.guides_directory, name="guides"),
    path("studio/ai-roadmap/", views.ai_roadmap, name="ai_roadmap"),
    path("p/<slug:slug>/", views.pseo_detail, name="pseo_detail"),
]
