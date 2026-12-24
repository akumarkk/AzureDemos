#!/usr/bin/env python3
"""List tables visible to the connected Oracle user for selected schemas."""

import argparse
import os
import sys
from pathlib import Path

from env_mapper import EnvMapper


def load_credentials(environment: str) -> dict:
    """Read the connection values named by the existing environment mapping."""
    if Path('.env').exists():
        try:
            from dotenv import load_dotenv
        except ImportError as exc:
            raise RuntimeError(
                'A .env file exists, but python-dotenv is not installed.'
            ) from exc
        load_dotenv('.env')

    mapper = EnvMapper('env.mapping')
    mapper.load_mapping(environment)
    credentials = {}
    missing = []
    for parameter in ('host', 'port', 'user', 'password', 'service_name'):
        env_var = mapper.mapping.get(parameter)
        if not env_var:
            missing.append(f'mapping for {parameter}')
        elif not os.getenv(env_var):
            missing.append(f'{env_var} (for {parameter})')
        else:
            credentials[parameter] = os.environ[env_var]
    if missing:
        raise ValueError('Missing configuration: ' + ', '.join(missing))
    return credentials


def list_tables(cursor, schemas: list) -> None:
    """Print tables visible in ALL_TABLES for each exact schema name."""
    for schema in schemas:
        cursor.execute(
            'SELECT table_name FROM all_tables WHERE owner = :owner ORDER BY table_name',
            owner=schema,
        )
        print(f'\n{schema}:')
        found = False
        for (table_name,) in cursor:
            print(f'  {table_name}')
            found = True
        if not found:
            print('  No accessible tables found.')


def main() -> int:
    parser = argparse.ArgumentParser(
        description='List accessible Oracle tables for exact schema names.'
    )
    parser.add_argument('--env', default='QA', help='Environment in env.mapping (default: QA)')
    parser.add_argument(
        '--schemas', nargs='+', required=True, metavar='SCHEMA',
        help='Exact schema names as displayed by the schema discovery command',
    )
    args = parser.parse_args()

    try:
        import oracledb
    except ImportError:
        print('Error: oracledb is not installed. Run: pip install oracledb', file=sys.stderr)
        return 1

    try:
        creds = load_credentials(args.env)
        dsn = oracledb.makedsn(
            host=creds['host'],
            port=int(creds['port']),
            service_name=creds['service_name'],
        )
        with oracledb.connect(user=creds['user'], password=creds['password'], dsn=dsn) as connection:
            with connection.cursor() as cursor:
                list_tables(cursor, args.schemas)
    except (OSError, ValueError, RuntimeError, oracledb.Error) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
