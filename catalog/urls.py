from django.urls import path
from . import views

app_name = 'catalog'

urlpatterns = [
    path('', views.media_list, name='list'),
    path('readiness/', views.readiness, name='readiness'),
    path('settings/', views.settings, name='settings'),
    path('media/<int:pk>/', views.media_detail, name='detail'),
    path('media/create/', views.media_create, name='create'),
    path('media/<int:pk>/edit/', views.media_edit, name='edit'),
    path('media/<int:pk>/delete/', views.media_delete, name='delete'),
    path('media/<int:pk>/items/create/', views.item_create, name='item_create'),
    path('media/<int:pk>/items/<int:item_pk>/edit/', views.item_edit, name='item_edit'),
    path('media/<int:pk>/items/<int:item_pk>/delete/', views.item_delete, name='item_delete'),
    path('media/<int:pk>/usage/', views.usage_add, name='usage_add'),
    path('media/<int:pk>/loan/', views.loan_add, name='loan_add'),
    path('media/<int:pk>/loan/<int:loan_pk>/return/', views.loan_return, name='loan_return'),
    # Genres
    path('genres/', views.genre_list, name='genre_list'),
    path('genres/create/', views.genre_create, name='genre_create'),
    path('genres/<int:pk>/delete/', views.genre_delete, name='genre_delete'),
    # External sync
    path('external/search/', views.external_search, name='external_search'),
    path('external/add-from-search/', views.external_ref_add_from_search, name='external_ref_add_from_search'),
    path('media/<int:pk>/external/add/', views.external_ref_add, name='external_ref_add'),
    path('media/<int:pk>/external/<int:ref_pk>/delete/', views.external_ref_delete, name='external_ref_delete'),
    path('media/<int:pk>/sync/', views.media_sync, name='media_sync'),
]
