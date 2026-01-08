from django.db import models

class Team(models.Model):
    name = models.CharField(max_length=200)
    hometown = models.CharField(max_length=200)
    
    def __str__(self):
        return self.name

class Match(models.Model):
    external_id = models.IntegerField(unique=True) #API-ID
    home_team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='home_matches')
    away_team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='away_matches')
    kickoff = models.DateTimeField()
    
    class Meta:
        ordering = ['kickoff']
        verbose_name_plural = 'Matches'

    def __str__(self):
        return f"{self.home_team} vs {self.away_team} ({self.kickoff.strftime('%d.%m.%Y')})"