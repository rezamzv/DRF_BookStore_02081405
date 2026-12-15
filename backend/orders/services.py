
from collections import defaultdict

from django.db import transaction
from rest_framework.exceptions import ValidationError

from books.models import BookEdition


def restore_order_stock(order):
    """
    Restore inventory once.
    The caller must hold a lock on the order inside atomic().
    """
    if not order.stock_deducted:
        return

    quantities = defaultdict(int)

    for edition_id, quantity in order.items.values_list(
        'edition_id',
        'quantity',
    ):
        quantities[edition_id] += quantity

    editions = {
        edition.id: edition
        for edition in BookEdition.objects.select_for_update()
        .filter(id__in=quantities.keys())
        .order_by('id')
    }

    if len(editions) != len(quantities):
        raise ValidationError({
            'inventory': 'An edition belonging to this order could not be found.'
        })

    for edition_id, quantity in quantities.items():
        edition = editions[edition_id]
        edition.stock_quantity += quantity
        edition.save(update_fields=['stock_quantity'])

    order.stock_deducted = False
    order.save(update_fields=['stock_deducted', 'updated_at'])
