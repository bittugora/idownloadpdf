import markdown
from django.contrib.syndication.views import Feed
from django.template.defaultfilters import truncatewords_html
from django.urls import reverse_lazy

from .models import Post
from .sanitize_html import sanitize_html


class LatestPostsFeed(Feed):
    title = "OpenLovePDF — PDF guides & tutorials"
    link = reverse_lazy("blog:post_list")
    description = (
        "Practical guides about PDFs, document conversion, privacy and productivity."
    )

    def items(self):
        return Post.published.all()[:10]

    def item_title(self, item):
        return item.safe_text("title")

    def item_description(self, item):
        body = sanitize_html(markdown.markdown(item.safe_text("body")))
        return truncatewords_html(body, 40)

    def item_pubdate(self, item):
        return item.publish

    def item_updateddate(self, item):
        return item.updated

    def item_link(self, item):
        return item.get_absolute_url()
