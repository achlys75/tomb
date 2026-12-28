from django.core.management.base import BaseCommand, CommandError

from catalog.models import Genre, MediaItem, MediaLoan


class Command(BaseCommand):
    help = 'Report existing data integrity problems without changing data.'

    def handle(self, *args, **options):
        problems = []

        root_names = {}
        for genre in Genre.objects.filter(parent__isnull=True).order_by('pk'):
            root_names.setdefault(genre.name, []).append(genre.pk)
        for name, ids in root_names.items():
            if len(ids) > 1:
                problems.append(f'duplicate root genre {name!r}: IDs {ids}')

        genres = list(Genre.objects.all().order_by('pk'))
        genre_parents = {genre.pk: genre.parent_id for genre in genres}
        for genre in genres:
            if genre.parent_id is None:
                continue
            if genre.parent_id == genre.pk:
                problems.append(f'genre ID {genre.pk}: genre is its own parent')
                continue

            visited = {genre.pk}
            parent_id = genre.parent_id
            while parent_id is not None:
                if parent_id in visited:
                    problems.append(
                        f'genre ID {genre.pk}: parent hierarchy contains a cycle'
                    )
                    break
                visited.add(parent_id)
                if parent_id not in genre_parents:
                    problems.append(
                        f'genre ID {genre.pk}: parent ID {parent_id} does not exist'
                    )
                    break
                parent_id = genre_parents[parent_id]

        for loan in MediaLoan.objects.all().order_by('pk'):
            if loan.status == 'returned' and loan.return_date is None:
                problems.append(
                    f'loan ID {loan.pk}: status is returned but return_date is missing'
                )
            if loan.status in ('out', 'overdue') and loan.return_date is not None:
                problems.append(
                    f'loan ID {loan.pk}: status is {loan.status} but return_date is set'
                )
            if loan.due_date is not None and loan.due_date < loan.loan_date:
                problems.append(
                    f'loan ID {loan.pk}: due_date {loan.due_date} is before '
                    f'loan_date {loan.loan_date}'
                )
            if loan.return_date is not None and loan.return_date < loan.loan_date:
                problems.append(
                    f'loan ID {loan.pk}: return_date {loan.return_date} is before '
                    f'loan_date {loan.loan_date}'
                )

        items = list(MediaItem.objects.all().order_by('pk'))
        items_by_id = {item.pk: item for item in items}
        for item in items:
            if item.parent_item_id is None:
                continue
            if item.parent_item_id == item.pk:
                problems.append(f'item ID {item.pk}: item is its own parent')
                continue

            visited = {item.pk}
            parent_id = item.parent_item_id
            while parent_id is not None:
                if parent_id in visited:
                    problems.append(f'item ID {item.pk}: parent hierarchy contains a cycle')
                    break
                visited.add(parent_id)
                parent = items_by_id.get(parent_id)
                if parent is None:
                    problems.append(f'item ID {item.pk}: parent ID {parent_id} does not exist')
                    break
                if parent.media_id != item.media_id:
                    problems.append(
                        f'item ID {item.pk}: parent ID {parent.pk} belongs to a different medium'
                    )
                    break
                parent_id = parent.parent_item_id

        if problems:
            self.stdout.write(self.style.WARNING('Data integrity problems found:'))
            for problem in problems:
                self.stdout.write(f'- {problem}')
            raise CommandError(
                f'{len(problems)} problem(s) found. No data was changed. '
                'Resolve the listed records before applying the integrity migration.'
            )

        self.stdout.write(self.style.SUCCESS('No data integrity problems found.'))
