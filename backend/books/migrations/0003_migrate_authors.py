from django.db import migrations


def migrate_authors(apps, schema_editor):
    Book = apps.get_model('books', 'Book')
    Author = apps.get_model('books', 'Author')

    for book in Book.objects.all():

        author_name = book.author.strip()

        if not author_name:
            continue

        parts = author_name.split(maxsplit=1)

        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ''

        author, created = Author.objects.get_or_create(
            first_name=first_name,
            last_name=last_name
        )

        book.author_record_id = author.id
        book.save(update_fields=['author_record'])


class Migration(migrations.Migration):

    dependencies = [
        ('books', '0002_book_author_record'),
    ]

    operations = [
        migrations.RunPython(
            migrate_authors,
            migrations.RunPython.noop
        ),
    ]