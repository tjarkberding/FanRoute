from django.contrib import admin

from .models import Station, Leg, Journey, Trip

admin.site.register(Station)
admin.site.register(Leg)
admin.site.register(Journey)
admin.site.register(Trip)
