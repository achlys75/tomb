from django import forms
from .models import (Media, MediaItem, Genre, RPCDetail, BookDetail, FilmDetail,
                     SerieDetail, MusikDetail, BoardGameDetail, VideospielDetail,
                     MediaUsage, MediaLoan, UserSettings)


class MediaForm(forms.ModelForm):
    class Meta:
        model = Media
        fields = ['title', 'original_title', 'media_type', 'genres', 'description', 'franchise',
                  'purchase_date', 'purchase_price', 'currency', 'location', 'condition', 'condition_notes',
                  'drm', 'is_digital', 'is_physical']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'condition_notes': forms.Textarea(attrs={'rows': 2}),
            'genres': forms.SelectMultiple(attrs={'id': 'genre-select'}),
            'purchase_date': forms.DateInput(attrs={'type': 'date'}),
            'franchise': forms.TextInput(attrs={'list': 'franchise-list', 'autocomplete': 'off'}),
            'location': forms.TextInput(attrs={'list': 'location-list', 'autocomplete': 'off'}),
        }


    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('is_digital') and cleaned.get('media_type') != 'ebook':
            cleaned['drm'] = ''
        return cleaned


class UserSettingsForm(forms.ModelForm):
    class Meta:
        model = UserSettings
        fields = ['default_currency']


class GenreForm(forms.ModelForm):
    class Meta:
        model = Genre
        fields = ['name', 'parent']


class MediaItemForm(forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = ['parent_item', 'item_type', 'title', 'description', 'location', 'condition', 'condition_notes']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'condition_notes': forms.Textarea(attrs={'rows': 2}),
            'location': forms.TextInput(attrs={'list': 'location-list', 'autocomplete': 'off'}),
        }

    def __init__(self, *args, **kwargs):
        media = kwargs.pop('media', None)
        super().__init__(*args, **kwargs)
        if media:
            qs = MediaItem.objects.filter(media=media)
            if self.instance and self.instance.pk:
                exclude_ids = {self.instance.pk}
                frontier = [self.instance.pk]
                while frontier:
                    children = MediaItem.objects.filter(parent_item_id__in=frontier).values_list('id', flat=True)
                    new = [c for c in children if c not in exclude_ids]
                    exclude_ids.update(new)
                    frontier = new
                qs = qs.exclude(pk__in=exclude_ids)
            self.fields['parent_item'].queryset = qs


class RPCDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = RPCDetail
        fields = ['system', 'edition', 'category']


class BookDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = BookDetail
        fields = ['author', 'isbn', 'pages', 'publisher', 'publication_year', 'read_date', 'rating']
        widgets = {
            'read_date': forms.DateInput(attrs={'type': 'date'}),
        }


class FilmDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = FilmDetail
        fields = ['director', 'duration_minutes', 'fsk', 'studio', 'release_year']


class SerieDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = SerieDetail
        fields = ['creator', 'network', 'seasons', 'episodes', 'release_year', 'end_year']


class MusikDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = MusikDetail
        fields = ['artist', 'label', 'release_year']


class BoardGameDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = BoardGameDetail
        fields = ['min_players', 'max_players', 'playtime_minutes', 'min_age', 'designers']


class VideospielDetailForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = VideospielDetail
        fields = ['platform', 'developer', 'publisher', 'release_year']


class MediaUsageForm(forms.ModelForm):
    class Meta:
        model = MediaUsage
        fields = ['usage_type', 'usage_date', 'session_info', 'participants', 'notes']
        widgets = {
            'usage_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }


class MediaLoanForm(forms.ModelForm):
    class Meta:
        model = MediaLoan
        fields = ['borrower_name', 'borrower_contact', 'loan_date', 'due_date', 'notes']
        widgets = {
            'loan_date': forms.DateInput(attrs={'type': 'date'}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }
