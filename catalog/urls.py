from django.urls import path
from . import views

app_name = 'catalog'

urlpatterns = [
    path('', views.media_list, name='list'),
    path('media/<int:pk>/', views.media_detail, name='detail'),
    path('media/create/', views.media_create, name='create'),
    path('media/<int:pk>/edit/', views.media_edit, name='edit'),
    path('media/<int:pk>/delete/', views.media_delete, name='delete'),
    path('media/<int:pk>/items/create/', views.item_create, name='item_create'),
    path('media/<int:pk>/items/<int:item_pk>/edit/', views.item_edit, name='item_edit'),
    path('media/<int:pk>/items/<int:item_pk>/delete/', views.item_delete, name='item_delete'),
    path('media/<int:pk>/usage/', views.usage_add, name='usage_add'),
    path('media/<int:pk>/loan/', views.loan_add, name='loan_add'),
]
