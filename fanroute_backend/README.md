Run the backend tests with `python manage.py test`.

Journey search (`GET /api/journeys/search/`) returns `200` with an empty `journeys` list when
both places are known but no Journeys match. If a place is not recognised, it returns `400` with
`{"code": "unknown_places", "fields": {"origin": "entered text"}}`; `fields` contains each
unrecognised `origin` and/or `destination` with the original input. Transitous HTTP errors,
timeouts and connection failures return `502` with `{"code": "timetable_unavailable"}`.
