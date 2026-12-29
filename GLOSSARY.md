# FanRoute

Helps football fans plan away trips by showing where they might meet other fan groups on the train.

## Language

**Journey**:
One concrete train connection from an origin to a destination, made of one or more **Legs**.
_Avoid_: Route, connection

**Leg**:
A single ride on one vehicle (train, tram or bus) between two stops, as part of a **Journey**. Walking between stops is not a Leg.
_Avoid_: Segment

**Intermediate stop**:
A scheduled stop between a Leg's origin and destination.

**Trip**:
A plan to travel between two places on one date, holding one or more **Journey options**. It belongs either to the user or to a **Fan group**. A user's Trip holds exactly one Journey option, the one they chose; a Fan group's Trip can hold several, because it is unknown which one the group will ride.

**Journey option**:
A **Journey** that a **Trip** might take. The options of a Trip are alternatives: only one is actually ridden.

**Fan group**:
The away team's supporters travelling to one match.

**Matchday**:
A league's official round of matches (German: Spieltag). It can span several days and can fall midweek. The next Matchday is the earliest one that still has a match to be played.
_Avoid_: Game day

**Encounter**:
A possible meeting between a **Trip** and a **Fan group's** Trip on one **Shared stretch**. It is counted once per Fan group and stretch, however many **Journey options** include it.

**Shared stretch**:
The longest part of a ride that two **Trips** both might take on the same vehicles. It covers one or more consecutive **Legs**, and may begin or end partway through a Leg when one side boards or alights at a stop in between.
_Avoid_: Shared segment, shared travel segment, run

**Coverage**:
How many of a **Fan group's** distinct **Journey options** include a **Shared stretch**, out of all of them. It hints at how likely an **Encounter** is; it is not a probability.
