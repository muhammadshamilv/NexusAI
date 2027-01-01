from common.admin_tools import LookOnlyAdmin
from django.contrib import admin

from .models import PersonLabel


@admin.register(PersonLabel)
class PersonLabelAdmin(LookOnlyAdmin):
    # The sentence is left out of the list on purpose: it is free text a person typed.
    list_display = ("case", "upper_type", "lower_type", "carried", "headwear", "created_at")
