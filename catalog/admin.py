from django import forms
from django.contrib import admin
from .genre_utils import get_genre_descendant_ids
from .models import (Media, MediaItem, Genre, GenreTranslation, RPCDetail, BookDetail,
                     FilmDetail, SerieDetail, MusikDetail, BoardGameDetail, VideospielDetail,
                     MediaUsage, MediaLoan, ExternalReference)


class GenreTranslationInline(admin.TabularInline):
    model = GenreTranslation
    extra = 1


class GenreAdminForm(forms.ModelForm):
    class Meta:
        model = Genre
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            excluded_ids = get_genre_descendant_ids(self.instance.pk)
            self.fields['parent'].queryset = Genre.objects.exclude(
                pk__in=excluded_ids,
            )


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    form = GenreAdminForm
    list_display = ['display_name', 'parent']
    list_filter = ['parent']
    search_fields = ['name', 'translations__name']
    inlines = [GenreTranslationInline]


class MediaItemInline(admin.TabularInline):
    model = MediaItem
    extra = 1
    fields = ['item_type', 'title', 'parent_item', 'location', 'condition']


@admin.register(Media)
class MediaAdmin(admin.ModelAdmin):
    list_display = ['title', 'media_type', 'owner', 'is_digital', 'is_physical', 'created_at']
    list_filter = ['media_type', 'genres', 'is_digital', 'is_physical', 'created_at']
    search_fields = ['title', 'original_title', 'franchise']
    filter_horizontal = ['genres']
    date_hierarchy = 'created_at'
    inlines = [MediaItemInline]


@admin.register(MediaItem)
class MediaItemAdmin(admin.ModelAdmin):
    list_display = ['title', 'item_type', 'media', 'parent_item', 'location']
    list_filter = ['item_type', 'media__media_type']
    search_fields = ['title', 'media__title']


@admin.register(RPCDetail)
class RPCDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'system', 'edition', 'category']
    list_filter = ['system', 'category']
    search_fields = ['media__title', 'system']


@admin.register(BookDetail)
class BookDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'author', 'isbn', 'read_date', 'rating']
    list_filter = ['read_date', 'rating']
    search_fields = ['media__title', 'author', 'isbn']


@admin.register(MediaUsage)
class MediaUsageAdmin(admin.ModelAdmin):
    list_display = ['media', 'user', 'usage_type', 'usage_date']
    list_filter = ['usage_type', 'usage_date']
    search_fields = ['media__title', 'user__username']
    date_hierarchy = 'usage_date'


@admin.register(MediaLoan)
class MediaLoanAdmin(admin.ModelAdmin):
    list_display = ['media', 'borrower_name', 'loan_date', 'due_date', 'status']
    list_filter = ['status', 'loan_date']
    search_fields = ['media__title', 'borrower_name']
    date_hierarchy = 'loan_date'


@admin.register(ExternalReference)
class ExternalReferenceAdmin(admin.ModelAdmin):
    list_display = ['media', 'source', 'external_id', 'last_synced']
    list_filter = ['source', 'last_synced']
    search_fields = ['media__title', 'external_id']


@admin.register(FilmDetail)
class FilmDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'director', 'release_year']
    search_fields = ['media__title', 'director']


@admin.register(SerieDetail)
class SerieDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'network', 'seasons', 'release_year']
    search_fields = ['media__title', 'network']


@admin.register(MusikDetail)
class MusikDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'artist', 'label', 'release_year']
    search_fields = ['media__title', 'artist']


@admin.register(BoardGameDetail)
class BoardGameDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'min_players', 'max_players', 'playtime_minutes']
    search_fields = ['media__title']


@admin.register(VideospielDetail)
class VideospielDetailAdmin(admin.ModelAdmin):
    list_display = ['media', 'platform', 'developer', 'release_year']
    list_filter = ['platform']
    search_fields = ['media__title', 'developer', 'publisher']
