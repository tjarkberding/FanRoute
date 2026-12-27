const TIME_ZONE = "Europe/Berlin";
const HOUR_MS = 3_600_000;

export function formatTime(isoString: string): string {
  return new Date(isoString).toLocaleTimeString("de-DE", {
    timeZone: TIME_ZONE,
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDay(isoString: string): string {
  return new Date(isoString).toLocaleDateString("de-DE", {
    timeZone: TIME_ZONE,
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
  });
}

/** German local date and time in the format of date and time inputs. */
export function toDateTimeInputs(date: Date): { date: string; time: string } {
  const [day, time] = date
    .toLocaleString("sv-SE", {
      timeZone: TIME_ZONE,
      dateStyle: "short",
      timeStyle: "short",
    })
    .split(" ");
  return { date: day, time };
}

export function nextFullHour(): Date {
  return new Date((Math.floor(Date.now() / HOUR_MS) + 1) * HOUR_MS);
}
