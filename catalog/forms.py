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
            # Nur Items desselben Mediums als Parent erlauben
            self.fields['parent_item'].queryset = MediaItem.objects.filter(media=media)


class RPCDetailForm(forms.ModelForm):
    class Meta:
        model = RPCDetail
        fields = ['system', 'edition', 'category', 'rpggeek_id']


class BookDetailForm(forms.ModelForm):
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
