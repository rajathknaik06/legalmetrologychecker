from django import forms
from django.conf import settings
from PIL import Image
from .models import CATEGORIES, Scan


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *a, **kw):
        kw.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*", "class": "form-control"}))
        super().__init__(*a, **kw)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data if d]
        return [single(data, initial)] if data else []


def validate_image(f, max_mb):
    if f.size > max_mb * 1024 * 1024:
        raise forms.ValidationError(f"Image is larger than {max_mb} MB.")
    try:
        Image.open(f).verify()
    except Exception:
        raise forms.ValidationError("File is not a valid image.")
    f.seek(0)


class ScanForm(forms.Form):
    product_name = forms.CharField(max_length=200, label="Product name (as per label)")
    brand = forms.CharField(max_length=120, required=False)
    category = forms.ChoiceField(choices=CATEGORIES)
    image = forms.ImageField(required=False, label="Label / package photo", widget=forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}))
    listing_text = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 5}), label="E-commerce listing / product information text (optional)")
    listing_url = forms.URLField(required=False, label="Listing URL")
    location = forms.CharField(max_length=200, required=False, label="Inspection location / store")
    is_imported = forms.BooleanField(required=False, label="Imported product")
    perishable = forms.BooleanField(required=False, label="Perishable (needs best-before / use-by)")
    panel_shape = forms.ChoiceField(choices=Scan.SHAPES, initial="flat", label="Principal display panel shape")
    panel_width_mm = forms.FloatField(required=False, min_value=5, max_value=3000, label="Panel width (mm)")
    panel_height_mm = forms.FloatField(required=False, min_value=5, max_value=3000, label="Panel height (mm)")
    photo_width_mm = forms.FloatField(required=False, min_value=5, max_value=3000, label="Real width covered by the photo (mm)",
                                      help_text="Leave empty if the photo is cropped to the full flat panel width.")
    evidence = MultipleFileField(required=False, label="Supporting evidence photos")
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}), label="Inspector notes")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for name, f in self.fields.items():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = "form-check-input"
            elif isinstance(w, forms.Select):
                w.attrs["class"] = "form-select"
            elif name not in ("evidence",):
                w.attrs["class"] = (w.attrs.get("class", "") + " form-control").strip()

    def clean_image(self):
        f = self.cleaned_data.get("image")
        if f:
            validate_image(f, settings.MAX_IMAGE_MB)
        return f

    def clean_evidence(self):
        files = self.cleaned_data.get("evidence") or []
        for f in files:
            validate_image(f, settings.MAX_IMAGE_MB)
        return files

    def clean(self):
        d = super().clean()
        if not d.get("image") and not d.get("listing_text", "").strip():
            raise forms.ValidationError("Upload a label photo, or paste the product listing text.")
        return d
