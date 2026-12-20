"""Unit search (PRD FR-2): Meilisearch index of active Property Units, with a
MariaDB fallback when Meilisearch isn't configured or doesn't answer.

- params.py    validate search.units input into SearchParams (pure)
- documents.py build the search document for one unit from the database
- meili.py     tiny Meilisearch HTTP client + filter/sort translation
- db.py        the same search in SQL (dev, tests, Meilisearch outage)
- sync.py      keep the index in step with units and listings (background jobs)
- query_parse.py  Arabic free text -> filters via Claude (background job)
"""
