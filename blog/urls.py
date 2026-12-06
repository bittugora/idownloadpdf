from django.urls import path

from . import views
from .feeds import LatestPostsFeed

app_name = "blog"

urlpatterns = [
    path("blog/", views.post_list, name="post_list"),
    path("blog/tag/<slug:tag_slug>/", views.post_list, name="post_list_by_tag"),
    path("blog/feed/", LatestPostsFeed(), name="post_feed"),
    path("blog/<slug:post>/comment/", views.post_comment, name="post_comment"),
    path("blog/<slug:post>/share/", views.post_share, name="post_share"),
    path("blog/<slug:post>/share/save/", views.share_save, name="share_save"),
    path("blog/<slug:post>/share/webhook/", views.share_webhook, name="share_webhook"),
    path("blog/<slug:post>/share/<str:platform>/go/", views.share_go, name="share_go"),
    path("blog/<slug:post>/social-image/<str:platform>.png", views.social_card, name="social_card"),
    path("<slug:post>/", views.post_detail, name="post_detail"),
]
