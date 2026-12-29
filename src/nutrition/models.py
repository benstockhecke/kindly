"""
kindly's own food database (ADR-0089): nutrient values per 100 g from BLS 4.0
and Ciqual 2025, and a directory of food names from diaries with the food
each one stands for. Both are shared and hold nothing about any person, so
they have no row-level security: the directory grows once per name for
everyone and saves looking a name up again.

``Pending`` is the only personal table: "this person has names that still
need a look". It holds no name, only the person and the time.
"""

from __future__ import annotations

from django.db import models


class Food(models.Model):
    BLS, CIQUAL = "bls", "ciqual"

    source = models.CharField(max_length=10)
    code = models.CharField(max_length=20)
    name_de = models.CharField(max_length=300, blank=True, default="")
    name_en = models.CharField(max_length=300, blank=True, default="")
    name_fr = models.CharField(max_length=300, blank=True, default="")
    values = models.JSONField(default=dict)  # nutrient key (nutrients.py) -> amount per 100 g
    kcal = models.FloatField(null=True, blank=True)

    class Meta:
        db_table = "nutrition_food"
        constraints = [models.UniqueConstraint(fields=["source", "code"], name="food_unique_code")]

    def __str__(self) -> str:
        return self.name_de or self.name_en


class FoodName(models.Model):
    """A name as it appears in food diaries, normalised, and what it stands for."""

    EXACT, CODE, MODEL, NONE = "exact", "code", "model", "none"

    name = models.CharField(max_length=200, unique=True)
    food = models.ForeignKey(Food, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    method = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nutrition_food_name"


class Pending(models.Model):
    """A person whose diary has names the directory does not know yet."""

    subject = models.OneToOneField("core.Subject", on_delete=models.DB_CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "nutrition_pending"
