
import json
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.core.management import call_command
from django.db import transaction
from django.utils.text import slugify

from books.models import (
    Book,
    Category,
    Author,
    Publisher,
    BookEdition,
    BookImage,
)


class Command(BaseCommand):
    help = "Import the 150-book sample dataset."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            default="book_dataset/data/books.json",
        )
        parser.add_argument(
            "--update",
            action="store_true",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        file_path = Path(options["file"])

        if not file_path.exists():
            raise CommandError(
                f"Dataset file not found: {file_path}"
            )

        with open(file_path, encoding="utf-8") as file:
            dataset = json.load(file)

        created_books = 0
        updated_books = 0
        created_editions = 0
        created_images = 0

        for item in dataset["books"]:

            # Category
            category, _ = Category.objects.get_or_create(
                slug=slugify(item["category"]),
                defaults={
                    "name": item["category"]
                }
            )

            # Author
            author = None

            if item.get("author_first_name"):
                author, _ = Author.objects.get_or_create(
                    first_name=item["author_first_name"],
                    last_name=item.get("author_last_name", ""),
                )

            # Publisher
            publisher = None

            if item.get("publisher"):
                publisher, _ = Publisher.objects.get_or_create(
                    name=item["publisher"]
                )

            # Book data
            book_defaults = {
                "description": item.get("description", ""),
                "price": Decimal(str(item["price_irr"])),
                "category": category,
                "author": author,
                "publisher": publisher,
                "isbn_10": item.get("isbn_10") or None,
                "isbn_13": item.get("isbn_13") or None,
                "language": item.get("language", "English"),
                "pages": item.get("pages") or None,
                "edition": item.get("edition", ""),
                "publication_date": (
                                        item["publication_date"]
                                        if item.get("publication_date")
                                        and len(item["publication_date"]) == 10
                                        and item["publication_date"][:4].isdigit()
                                        and 1000 <= int(item["publication_date"][:4]) <= 9999
                                        else None
                                    ),
            }

            book = Book.objects.filter(
                title=item["title"]
            ).first()

            if book:
                if options["update"]:
                    for field, value in book_defaults.items():
                        setattr(book, field, value)

                    book.save()
                    updated_books += 1

            else:
                book = Book.objects.create(
                    title=item["title"],
                    **book_defaults,
                )
                created_books += 1

            # Book edition
            _, edition_created = BookEdition.objects.get_or_create(
                book=book,
                format=item["format"],
                defaults={
                    "isbn_13": item.get("isbn_13") or None,
                    "price": Decimal(str(item["price_irr"])),
                    "stock_quantity": item["stock_quantity"],
                    "is_available": item["is_available"],
                }
            )

            if edition_created:
                created_editions += 1

            # Shared placeholder image
            _, image_created = BookImage.objects.get_or_create(
                book=book,
                is_primary=True,
                defaults={
                    "image": "books/images/book-placeholder.png",
                    "alt_text": "Book cover placeholder",
                }
            )

            if image_created:
                created_images += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Dataset import completed successfully.\n"
                f"Books created: {created_books}\n"
                f"Books updated: {updated_books}\n"
                f"Editions created: {created_editions}\n"
                f"Images created: {created_images}"
            )
        )
