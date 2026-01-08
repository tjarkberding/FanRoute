from django.contrib import admin

from .models import Station, Leg, Journey

admin.site.register(Station)
admin.site.register(Leg)
admin.site.register(Journey)
