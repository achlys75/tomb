"""Sync-Service für externe Datenquellen"""
from django.utils import timezone
from django.utils.translation import gettext as _
from django.conf import settings
from ..models import Media, ExternalReference, ExternalSource
from .bgg import BGGClient, RPGGeekClient
from .discogs import DiscogsClient


class SyncService:
    """Synchronisiert Medien mit externen Quellen"""
    
    def __init__(self):
        bgg_token = getattr(settings, 'BGG_TOKEN', '')
        discogs_token = getattr(settings, 'DISCOGS_TOKEN', '')
        self.bgg = BGGClient(token=bgg_token)
        self.rpggeek = RPGGeekClient(token=bgg_token)
        self.discogs = DiscogsClient(token=discogs_token)
    
    def sync_media(self, media):
        """Synchronisiere ein Medium mit allen verknüpften Quellen"""
        results = []
        for ref in media.external_refs.all():
            try:
                data = self._fetch_from_source(ref)
                if data:
                    ref.sync_data = data
                    ref.last_synced = timezone.now()
                    ref.save()
                    results.append({'source': ref.source, 'success': True})
                else:
                    results.append({'source': ref.source, 'success': False, 'error': _('No data')})
            except Exception as e:
                results.append({'source': ref.source, 'success': False, 'error': str(e)})
        return results
    
    def _fetch_from_source(self, ref):
        """Hole Daten von einer spezifischen Quelle"""
        if ref.source == ExternalSource.RPGGEEK:
            return self.rpggeek.get_thing(ref.external_id, type='rpgitem')
        elif ref.source == ExternalSource.BOARDGAMEGEEK:
            return self.bgg.get_thing(ref.external_id, type='boardgame')
        elif ref.source == ExternalSource.DISCOGS:
            return self.discogs.get_release(ref.external_id)
        return None
    
    def search_external(self, source, query):
        """Suche in einer externen Quelle"""
        if source == ExternalSource.RPGGEEK:
            return self.rpggeek.search_rpg(query)
        elif source == ExternalSource.BOARDGAMEGEEK:
            return self.bgg.search(query, type='boardgame')
        elif source == ExternalSource.DISCOGS:
            result = self.discogs.search(query)
            # Discogs gibt {'results': [...]} zurück
            return result.get('results', []) if isinstance(result, dict) else []
        return []
