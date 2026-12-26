from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Media, MediaType, RPCDetail, BookDetail, MediaUsage, MediaLoan
from .forms import MediaForm, RPCDetailForm, BookDetailForm, MediaUsageForm, MediaLoanForm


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
    form = MediaForm()
    rpg_form = RPCDetailForm()
    book_form = BookDetailForm()
    
    if request.method == 'POST':
        form = MediaForm(request.POST)
        rpg_form = RPCDetailForm(request.POST)
        book_form = BookDetailForm(request.POST)
        
        # Erst Hauptformular validieren
        if form.is_valid():
            media_type = form.cleaned_data['media_type']
            
            # Prüfe ob Detail-Formulare für den Typ gültig sind
            detail_valid = True
            if media_type == MediaType.RPG:
                detail_valid = rpg_form.is_valid()
            elif media_type in [MediaType.BOOK, MediaType.ROMAN]:
                detail_valid = book_form.is_valid()
            
            if detail_valid:
                media = form.save(commit=False)
                media.owner = request.user
                media.save()
                
                # Spezifische Details speichern
                if media_type == MediaType.RPG:
                    rpg_detail = rpg_form.save(commit=False)
                    rpg_detail.media = media
                    rpg_detail.save()
                elif media_type in [MediaType.BOOK, MediaType.ROMAN]:
                    book_detail = book_form.save(commit=False)
                    book_detail.media = media
                    book_detail.save()
                
                messages.success(request, 'Medium wurde angelegt.')
                return redirect('catalog:list')
    
    return render(request, 'catalog/media_form.html', {
        'form': form,
        'rpg_form': rpg_form,
        'book_form': book_form,
        'media_types': MediaType.choices,
    })


@login_required
def media_edit(request, pk):
    """Medium bearbeiten"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    
    # Vorhandene Details laden
    rpg_detail = getattr(media, 'rpg_detail', None)
    book_detail = getattr(media, 'book_detail', None)
    
    if request.method == 'POST':
        form = MediaForm(request.POST, instance=media)
        rpg_form = RPCDetailForm(request.POST, instance=rpg_detail) if rpg_detail else RPCDetailForm(request.POST)
        book_form = BookDetailForm(request.POST, instance=book_detail) if book_detail else BookDetailForm(request.POST)
        
        if form.is_valid():
            media_type = form.cleaned_data['media_type']
            
            detail_valid = True
            if media_type == MediaType.RPG:
                detail_valid = rpg_form.is_valid()
            elif media_type in [MediaType.BOOK, MediaType.ROMAN]:
                detail_valid = book_form.is_valid()
            
            if detail_valid:
                form.save()
                
                # Details aktualisieren oder erstellen
                if media_type == MediaType.RPG:
                    if rpg_detail:
                        rpg_form.save()
                    else:
                        rd = rpg_form.save(commit=False)
                        rd.media = media
                        rd.save()
                    # Alte Book-Details löschen falls Typ geändert
                    if book_detail:
                        book_detail.delete()
                elif media_type in [MediaType.BOOK, MediaType.ROMAN]:
                    if book_detail:
                        book_form.save()
                    else:
                        bd = book_form.save(commit=False)
                        bd.media = media
                        bd.save()
                    # Alte RPG-Details löschen falls Typ geändert
                    if rpg_detail:
                        rpg_detail.delete()
                else:
                    # Andere Typen: alte Details löschen
                    if rpg_detail:
                        rpg_detail.delete()
                    if book_detail:
                        book_detail.delete()
                
                messages.success(request, 'Medium wurde aktualisiert.')
                return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaForm(instance=media)
        rpg_form = RPCDetailForm(instance=rpg_detail) if rpg_detail else RPCDetailForm()
        book_form = BookDetailForm(instance=book_detail) if book_detail else BookDetailForm()
    
    return render(request, 'catalog/media_form.html', {
        'form': form,
        'rpg_form': rpg_form,
        'book_form': book_form,
        'media': media,
        'media_types': MediaType.choices,
    })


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
        form = MediaUsageForm(request.POST)
        if form.is_valid():
            usage = form.save(commit=False)
            usage.media = media
            usage.user = request.user
            usage.save()
            messages.success(request, 'Nutzung wurde hinzugefügt.')
            return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaUsageForm()
    
    return render(request, 'catalog/usage_form.html', {'form': form, 'media': media})


@login_required
def loan_add(request, pk):
    """Verleih hinzufügen"""
    media = get_object_or_404(Media, pk=pk, owner=request.user)
    
    if request.method == 'POST':
        form = MediaLoanForm(request.POST)
        if form.is_valid():
            loan = form.save(commit=False)
            loan.media = media
            loan.save()
            messages.success(request, 'Verleih wurde hinzugefügt.')
            return redirect('catalog:detail', pk=media.pk)
    else:
        form = MediaLoanForm()
    
    return render(request, 'catalog/loan_form.html', {'form': form, 'media': media})
