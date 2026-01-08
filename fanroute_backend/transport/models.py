from django.db import models

class Station(models.Model):
    name = models.CharField(max_length=200)
    ibnr = models.CharField(max_length=20, unique=True) #DB-intern ID
    
    def __str__(self) -> str:
        return self.name

class Journey(models.Model):
    origin = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='departures')
    destination = models.ForeignKey(Station, on_delete=models.CASCADE, related_name="arrivals")
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    
    def __str__(self) -> str:
        return f"{self.origin} ({self.departure_time.strftime('%d.%m %H:%M')}) → {self.destination} ({self.arrival_time.strftime('%d.%m %H:%M')})"

    
class Leg(models.Model):
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name='legs')
    origin = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='leg_departures')
    destination = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='leg_arrivals')
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    train_type = models.CharField(max_length=20, blank=True)
    train_number = models.CharField(max_length=50, blank=True)
    sequence = models.PositiveIntegerField(default=0)  # order within a journey
    
    class Meta:
        ordering = ['journey', 'sequence']
        
    def __str__(self):
        return f"{self.origin} ({self.departure_time.strftime('%d.%m %H:%M')}) → {self.destination} ({self.arrival_time.strftime('%d.%m %H:%M')})"
