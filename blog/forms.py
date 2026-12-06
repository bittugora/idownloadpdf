from django import forms

from .models import Comment


class CommentForm(forms.ModelForm):
    # Honeypot: hidden from humans, irresistible to naive bots.
    website = forms.CharField(required=False, widget=forms.HiddenInput, label="")

    class Meta:
        model = Comment
        fields = ["name", "email", "body"]
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name", "maxlength": 80}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "body": forms.Textarea(attrs={"rows": 5, "maxlength": 4000}),
        }

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("Spam detected.")
        return ""
