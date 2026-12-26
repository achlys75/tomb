from django import forms
from .models import Media, MediaItem, Genre, RPCDetail, BookDetail, MediaUsage, MediaLoan


class MediaForm(forms.ModelForm):
    class Meta:
        model = Media
        fields = ['title', 'original_title', 'media_type', 'genres', 'description', 'franchise', 
                  'purchase_date', 'purchase_price', 'location', 'condition',
                  'is_digital', 'is_physical']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'genres': forms.CheckboxSelectMultiple(),
        }


class MediaItemForm(forms.ModelForm):
    class Meta:
        model = MediaItem
        fields = ['parent_item', 'item_type', 'title', 'description', 'location', 'condition']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        media = kwargs.pop('media', None)
        super().__init__(*args, **kwargs)
        if media:
            qs = MediaItem.objects.filter(media=media)
            # Bei Bearbeitung: sich selbst und eigene Nachkommen ausschließen (Zirkelbezug)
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
    # Pflichtfelder nicht als HTML-required rendern, da das Formular
    # je nach Medientyp per JavaScript ein-/ausgeblendet wird.
    use_required_attribute = False
    
    class Meta:
        model = RPCDetail
        fields = ['system', 'edition', 'category']


class BookDetailForm(forms.ModelForm):
    use_required_attribute = False
    
    class Meta:
        model = BookDetail
        fields = ['author', 'isbn', 'pages', 'publisher', 'publication_year', 'read_date', 'rating']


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
