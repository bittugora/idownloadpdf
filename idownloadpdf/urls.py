import os

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic.base import RedirectView, TemplateView
from django.views.i18n import set_language
from django.views.static import serve

from blog.sitemaps import PostSitemap
from core.sitemaps import CoreSitemap
from core.views import offline
from studio.sitemaps import StudioCoreSitemap, StudioPseoSitemap
from tools.sitemaps import ToolsSitemap

sitemaps = {
    "posts": PostSitemap,
    "core": CoreSitemap,
    "studio": StudioCoreSitemap,
    "pseo": StudioPseoSitemap,
    "tools": ToolsSitemap,
}

urlpatterns = [
    path(
        "favicon.ico",
        RedirectView.as_view(url="/static/img/favicon.ico", permanent=True),
        name="favicon",
    ),
    path("offline/", offline, name="offline"),
    path(
        "robots.txt",
        TemplateView.as_view(template_name="robots.txt", content_type="text/plain"),
        name="robots",
    ),
    path(
        "ads.txt",
        TemplateView.as_view(template_name="ads.txt", content_type="text/plain"),
        name="ads_txt",
    ),
    path(
        "security.txt",
        TemplateView.as_view(template_name="security.txt", content_type="text/plain"),
        name="security_txt",
    ),
    path(
        ".well-known/security.txt",
        TemplateView.as_view(template_name="security.txt", content_type="text/plain"),
        name="security_txt_well_known",
    ),
    path("healthz/", TemplateView.as_view(template_name="healthz.txt", content_type="text/plain")),
]

# Monetisation, auth and payment callbacks are not language-prefixed so Stripe
# webhooks and ad postbacks always hit a stable URL.
urlpatterns += [
    path("", include("monetization.urls", namespace="monetization")),
]

urlpatterns += i18n_patterns(
    path("set-language/", set_language, name="set_language"),
    path(os.getenv("DJANGO_ADMIN_PATH", "admin/").strip("/") + "/", admin.site.urls),
    path("", include("core.urls")),
    path("", include("studio.urls")),
    path("", include("blog.urls", namespace="blog")),
    path("tools/", include("tools.urls")),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="django.contrib.sitemaps.views.sitemap"),
    path("ckeditor/", include("ckeditor_uploader.urls")),
    path("", include("pwa.urls")),
    prefix_default_language=False,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    if getattr(settings, "ENABLE_DEV_TOOLING", False):
        urlpatterns += [
            path("rosetta/", include("rosetta.urls")),
            path("django-check-seo/", include("django_check_seo.urls")),
        ]
else:
    # Media is normally served by nginx. This fallback only applies when the
    # app is exposed directly (e.g. a small VPS), and never for arbitrary dirs.
    # Only public blog imagery is mapped directly. Converted files are streamed
    # by views with signed, expiring URLs, never by guessing a media path.
    urlpatterns += [
        path(
            "media/blog/<path:path>",
            serve,
            {"document_root": os.path.join(settings.MEDIA_ROOT, "blog")},
        ),
        path(
            "media/ads/<path:path>",
            serve,
            {"document_root": os.path.join(settings.MEDIA_ROOT, "ads")},
        ),
    ]

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"
