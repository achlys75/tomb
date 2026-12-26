"""BoardGameGeek/RPGGeek XML API2 Client"""
import xml.etree.ElementTree as ET
import urllib.request
import urllib.parse
import time


class BGGClient:
    """Client für BGG/RPGGeek XML API2"""
    
    def __init__(self, base_url='https://boardgamegeek.com', token=None):
        self.base_url = base_url
        self.token = token
        self.last_request = 0
    
    def _rate_limit(self):
        """BGG erlaubt max 1 Request/Sekunde"""
        elapsed = time.time() - self.last_request
        if elapsed < 1.0:
            time.sleep(1.0 - elapsed)
        self.last_request = time.time()
    
    def _request(self, endpoint, params=None):
        """Führe API-Request aus"""
        self._rate_limit()
        
        url = f"{self.base_url}/xmlapi2/{endpoint}"
        if params:
            url += '?' + urllib.parse.urlencode(params)
        
        headers = {'User-Agent': 'TOMB/1.0'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            return response.read()
    
    def search(self, query, type='boardgame'):
        """Suche nach Spielen"""
        data = self._request('search', {'query': query, 'type': type})
        root = ET.fromstring(data)
        
        results = []
        for item in root.findall('item'):
            results.append({
                'id': item.get('id'),
                'type': item.get('type'),
                'name': item.find('name').get('value') if item.find('name') is not None else '',
                'year': item.find('yearpublished').get('value') if item.find('yearpublished') is not None else '',
            })
        return results
    
    def get_thing(self, id, type='boardgame'):
        """Hole Details zu einem Spiel"""
        data = self._request('thing', {'id': id, 'type': type, 'stats': 1})
        root = ET.fromstring(data)
        item = root.find('item')
        
        if item is None:
            return None
        
        result = {
            'id': item.get('id'),
            'type': item.get('type'),
            'name': '',
            'description': '',
            'year': '',
            'image': '',
            'thumbnail': '',
        }
        
        name_elem = item.find('name[@primary="true"]')
        if name_elem is None:
            name_elem = item.find('name')
        if name_elem is not None:
            result['name'] = name_elem.get('value', '')
        
        desc_elem = item.find('description')
        if desc_elem is not None:
            result['description'] = desc_elem.text or ''
        
        year_elem = item.find('yearpublished')
        if year_elem is not None:
            result['year'] = year_elem.get('value', '')
        
        image_elem = item.find('image')
        if image_elem is not None:
            result['image'] = image_elem.text or ''
        
        thumb_elem = item.find('thumbnail')
        if thumb_elem is not None:
            result['thumbnail'] = thumb_elem.text or ''
        
        return result


class RPGGeekClient(BGGClient):
    """RPGGeek-spezifischer Client"""
    def __init__(self, token=None):
        super().__init__(base_url='https://rpggeek.com', token=token)
    
    def search_rpg(self, query):
        return self.search(query, type='rpgitem')
    
    def search_item(self, query):
        return self.search(query, type='rpgitem')
