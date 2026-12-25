from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Media, MediaType


@login_required
def media_list(request):
    """Liste aller Medien"""
    media_items = Media.objects.filter(owner=request.user).select_related('rpg_detail', 'book_detail')
    
    media_type = request.GET.get('type')
    if media_type:
        media_items = media_items.filter(media_type=media_type)
    
    search = request.GET.get('search')
    if search:
        media_items = media_items.filter(title__icontains=search)
    
    context = {
        'media_items': media_items,
        'media_types': MediaType.choices,
        'current_type': media_type,
        'current_search': search,
    }
    
    if request.htmx:
        return render(request, 'catalog/_media_list.html', context)
    
    return render(request, 'catalog/media_list.html', context)


@login_required
def media_detail(request, pk):
    """Detailansicht eines Mediums"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    return render(request, 'catalog/media_detail.html', {'media': media})


@login_required
def media_create(request):
    """Neues Medium anlegen"""
    if request.method == 'POST':
        messages.success(request, 'Medium wurde angelegt.')
        return redirect('catalog:list')
    
    return render(request, 'catalog/media_form.html', {'media_types': MediaType.choices})


@login_required
def media_edit(request, pk):
    """Medium bearbeiten"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    
    if request.method == 'POST':
        messages.success(request, 'Medium wurde aktualisiert.')
        return redirect('catalog:detail', pk=media.pk)
    
    return render(request, 'catalog/media_form.html', {'media': media, 'media_types': MediaType.choices})


@login_required
def media_delete(request, pk):
    """Medium löschen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    
    if request.method == 'POST':
        media.delete()
        messages.success(request, 'Medium wurde gelöscht.')
        return redirect('catalog:list')
    
    return render(request, 'catalog/media_confirm_delete.html', {'media': media})


@login_required
def usage_add(request, pk):
    """Nutzung hinzufügen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    
    if request.method == 'POST':
        messages.success(request, 'Nutzung wurde hinzugefügt.')
        return redirect('catalog:detail', pk=media.pk)
    
    return render(request, 'catalog/usage_form.html', {'media': media})


@login_required
def loan_add(request, pk):
    """Verleih hinzufügen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    
    if request.method == 'POST':
        messages.success(request, 'Verleih wurde hinzugefügt.')
        return redirect('catalog:detail', pk=media.pk)
    
    return render(request, 'catalog/loan_form.html', {'media': media})
