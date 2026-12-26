"""Discogs API Client"""
import json
import urllib.request
import urllib.parse


class DiscogsClient:
    """Client für Discogs REST API"""
    
    def __init__(self, token=None, key=None, secret=None):
        self.token = token
        self.key = key
        self.secret = secret
        self.base_url = 'https://api.discogs.com'
    
    def _request(self, endpoint, params=None):
        """Führe API-Request aus"""
        url = f"{self.base_url}/{endpoint}"
        
        auth_params = {}
        if self.token:
            auth_params['token'] = self.token
        elif self.key and self.secret:
            auth_params['key'] = self.key
            auth_params['secret'] = self.secret
        
        if params:
            params = {**params, **auth_params}
        elif auth_params:
            params = auth_params
        
        if params:
            url += '?' + urllib.parse.urlencode(params)
        
        headers = {'User-Agent': 'TOMB/1.0'}
        req = urllib.request.Request(url, headers=headers)
        
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.loads(response.read())
    
    def search(self, query, type='release'):
        """Suche in Discogs"""
        return self._request('database/search', {'q': query, 'type': type})
    
    def get_release(self, id):
        """Hole Release-Details"""
        return self._request(f'releases/{id}')
    
    def get_master(self, id):
        """Hole Master-Release-Details"""
        return self._request(f'masters/{id}')
    
    def get_artist(self, id):
        """Hole Künstler-Details"""
        return self._request(f'artists/{id}')
