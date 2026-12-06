
from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name
    


class Author(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)

    biography = models.TextField(blank=True)
    birth_date = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f'{self.first_name} {self.last_name}'

    
class Publisher(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    website = models.URLField(blank=True)
    country = models.CharField(max_length=100, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name   


class Book(models.Model):

    title = models.CharField(max_length=200)
    author = models.ForeignKey(
        Author,
        on_delete=models.PROTECT,
        related_name='books',
        null=True,
        blank=True
    )

    publisher = models.ForeignKey(
    Publisher,
    on_delete=models.PROTECT,
    related_name='books',
    null=True,
    blank=True
)
    description = models.TextField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    cover_image = models.ImageField(
        upload_to='books/covers/',
        blank=True,
        null=True
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='books'
    )

    published_date = models.DateField(
        blank=True,
        null=True
    )

    isbn_10 = models.CharField(
    max_length=10,
    unique=True,
    null=True,
    blank=True
)

    isbn_13 = models.CharField(
        max_length=13,
        unique=True,
        null=True,
        blank=True
    )

    language = models.CharField(
        max_length=50,
        blank=True
    )

    pages = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    edition = models.CharField(
        max_length=100,
        blank=True
    )

    publication_date = models.DateField(
        null=True,
        blank=True
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_books'
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_books'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']


    def clean(self):
        super().clean()

        if self.isbn_10 and len(self.isbn_10) != 10:
            raise ValidationError({
                'isbn_10': 'ISBN-10 must contain exactly 10 characters.'
            })

        if self.isbn_13 and len(self.isbn_13) != 13:
            raise ValidationError({
                'isbn_13': 'ISBN-13 must contain exactly 13 characters.'
            })
        

    def __str__(self):
        return self.title


class BookImage(models.Model):
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='images'
    )

    image = models.ImageField(
        upload_to='books/images/'
    )

    alt_text = models.CharField(
        max_length=200,
        blank=True
    )

    is_primary = models.BooleanField(default=False)

    display_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_order', 'id']

    def __str__(self):
        return f'{self.book.title} - Image {self.id}'

class BookEdition(models.Model):

    FORMAT_CHOICES = [
        ('paperback', 'Paperback'),
        ('hardcover', 'Hardcover'),
        ('ebook', 'Ebook'),
        ('audiobook', 'Audiobook'),
    ]

    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='editions'
    )

    format = models.CharField(
        max_length=20,
        choices=FORMAT_CHOICES
    )

    isbn_13 = models.CharField(
        max_length=13,
        unique=True,
        null=True,
        blank=True
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    stock_quantity = models.PositiveIntegerField(default=0)

    is_available = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['format']

    def __str__(self):
        return f'{self.book.title} - {self.get_format_display()}'

