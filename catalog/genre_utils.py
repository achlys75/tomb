import unicodedata

from .models import Genre


def genre_sort_key(text):
    """Locale-independent alphabetical key for translated genre names."""
    normalized = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(char for char in normalized if not unicodedata.combining(char))


def get_genre_descendant_ids(genre_id):
    """Return a genre ID and all descendant IDs, tolerating existing cycles."""
    ids = {genre_id}
    frontier = [genre_id]
    while frontier:
        children = list(
            Genre.objects.filter(parent_id__in=frontier)
            .exclude(pk__in=ids)
            .values_list('id', flat=True)
        )
        ids.update(children)
        frontier = children
    return ids


def get_genre_tree():
    """Return flat, depth-first genre entries with nested children attached."""
    all_genres = list(Genre.objects.prefetch_related('translations').all())
    children = {}
    roots = []
    for genre in all_genres:
        if genre.parent_id:
            children.setdefault(genre.parent_id, []).append(genre)
        else:
            roots.append(genre)

    entries = []

    def walk(node, depth, root_name, parent_path, ancestors):
        if node.id in ancestors:
            return None
        display_name = node.display_name()
        path = f"{parent_path} → {display_name}" if parent_path else display_name
        entry = {
            'genre': node,
            'id': str(node.id),
            'depth': depth,
            'name': display_name,
            'path': path,
            'root': root_name,
            'children': [],
        }
        entries.append(entry)
        next_ancestors = ancestors | {node.id}
        for child in sorted(
            children.get(node.id, []),
            key=lambda genre: genre_sort_key(genre.display_name()),
        ):
            child_entry = walk(
                child, depth + 1, root_name, path, next_ancestors,
            )
            if child_entry is not None:
                entry['children'].append(child_entry)
        return entry

    for root in sorted(roots, key=lambda genre: genre_sort_key(genre.display_name())):
        walk(root, 0, root.name, '', set())
    return entries
