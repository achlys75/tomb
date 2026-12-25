from django.contrib import admin
from .models import Media, RPCDetail, BookDetail, MediaUsage, MediaLoan


@admin.register(Media)
class MediaAdmin(admin.ModelAdmin):
    list_display = ['title', 'media_type', 'owner', 'is_digital', 'is_physical', 'created_at']
    list_filter = ['media_type', 'is_digital', 'is_physical', 'created_at']
    search_fields = ['title', 'original_title', 'franchise']
    date_hierarchy = 'created_at'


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
