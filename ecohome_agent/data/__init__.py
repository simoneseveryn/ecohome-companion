"""Synthetic, grounded sustainability catalog covering the 5 core household pillars."""

from ecohome_agent.data.sustainability_catalog import (
    CATALOG_ITEMS,
    CatalogItemSpec,
    find_catalog_item,
    list_catalog_items_by_category,
    list_valid_item_types,
    resolve_item_alias,
)

__all__ = [
    "CATALOG_ITEMS",
    "CatalogItemSpec",
    "find_catalog_item",
    "list_catalog_items_by_category",
    "list_valid_item_types",
    "resolve_item_alias",
]
