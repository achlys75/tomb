"""Sync-Service für externe Datenquellen"""
from django.utils import timezone
from .models import Media, ExternalReference, ExternalSource
from .services.bgg import BGGClient, RPGGeekClient
from .services.discogs import DiscogsClient


class SyncService:
    """Synchronisiert Medien mit externen Quellen"""
    
    def __init__(self):
        self.bgg = BGGClient()
        self.rpggeek = RPGGeekClient()
        self.discogs = DiscogsClient()
    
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
                    results.append({'source': ref.source, 'success': False, 'error': 'Keine Daten'})
            except Exception as e:
                results.append({'source': ref.source, 'success': False, 'error': str(e)})
        return results
    
    def _fetch_from_source(self, ref):
        """Hole Daten von einer spezifischen Quelle"""
        if ref.source == ExternalSource.RPGGEEK:
            return self.rpggeek.get_thing(ref.external_id, type='rpg')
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
            return self.discogs.search(query)
        return []
