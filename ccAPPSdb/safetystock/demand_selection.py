"""Thin database adapter for the native order-coverage selector."""
from django.db import connections
from psycopg2.extensions import make_dsn


def select_demand(database, asof):
    import ccAPPS

    config = connections[database].settings_dict
    options = {
        target: config[source]
        for source, target in {
            'NAME': 'dbname', 'USER': 'user', 'PASSWORD': 'password',
            'HOST': 'host', 'PORT': 'port',
        }.items()
        if config.get(source)
    }
    try:
        return ccAPPS.inventory_demand_selection(
            make_dsn(connect_timeout=10, **options), asof.strftime('%Y-%m-%dT%H:%M:%S')
        )
    except ccAPPS.DataException as exc:
        raise ValueError(str(exc)) from exc
