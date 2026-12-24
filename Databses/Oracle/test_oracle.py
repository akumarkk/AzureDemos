#!/usr/bin/env python3
"""
Oracle Database Connection Tester - Simplified Version
Tests Oracle connectivity using env.mapping for credential configuration.
"""

import os
import sys
from pathlib import Path

try:
    from dotenv import load_dotenv
    HAS_DOTENV = True
except ImportError:
    HAS_DOTENV = False

from env_mapper import EnvMapper


class OracleTestSimple:
    """Simple Oracle connection tester."""
    
    def __init__(self):
        self.mapper = None
        self.connection = None
        self.cursor = None
    
    def setup(self, environment: str = 'QA') -> bool:
        """
        Setup mapper with environment.
        
        Args:
            environment: Environment name (QA, PROD, DEV)
            
        Returns:
            True if setup successful
        """
        try:
            self.mapper = EnvMapper('env.mapping')
            self.mapper.load_mapping(environment)
            return True
        except Exception as e:
            print(f"❌ Setup failed: {e}")
            return False
    
    def load_env_file(self) -> None:
        """Load .env file if exists."""
        if HAS_DOTENV and Path('.env').exists():
            print("📁 Loading .env file...\n")
            load_dotenv('.env')
    
    def show_config(self) -> bool:
        """
        Show configuration status.
        
        Returns:
            True if all variables are set
        """
        found, missing = self.mapper.print_status()
        return missing == 0
    
    def show_accessible_schemas(self, cursor) -> None:
        """Show the database context and other owners with accessible tables."""
        cursor.execute("""
            SELECT SYS_CONTEXT('USERENV', 'DB_NAME'),
                   SYS_CONTEXT('USERENV', 'CON_NAME'),
                   SYS_CONTEXT('USERENV', 'SERVICE_NAME'),
                   USER
            FROM dual
        """)
        db_name, con_name, service_name, current_user = cursor.fetchone()
        print(f"\nDatabase: {db_name}")
        print(f"Container: {con_name}")
        print(f"Service: {service_name}")
        print(f"Current user: {current_user}")

        cursor.execute("""
            SELECT owner, COUNT(*)
            FROM all_tables
            WHERE owner <> USER
            GROUP BY owner
            ORDER BY owner
        """)
        rows = cursor.fetchall()
        print("\nOther schemas with accessible tables:")
        if not rows:
            print("  None")
        for owner, table_count in rows:
            print(f"  {owner}: {table_count} table(s)")

    def test_oracledb(self, schemas: bool = False) -> bool:
        """Test connection with oracledb library."""
        try:
            import oracledb
        except ImportError:
            print("❌ oracledb not installed: pip install oracledb")
            return False
        
        try:
            creds = self.mapper.get_credentials()
            
            print("\n🔌 Connecting to Oracle Database...\n")
            
            dsn = oracledb.makedsn(
                host=creds['host'],
                port=int(creds['port']),
                service_name=creds['service_name']
            )
            
            conn = oracledb.connect(
                user=creds['user'],
                password=creds['password'],
                dsn=dsn
            )
            
            print("✅ Connection successful!")
            print(f"   Host: {creds['host']}:{creds['port']}")
            print(f"   User: {creds['user']}")
            print(f"   Service: {creds['service_name']}")
            
            try:
                cursor = conn.cursor()
                try:
                    if schemas:
                        self.show_accessible_schemas(cursor)
                    else:
                        # Quick queries
                        cursor.execute("SELECT * FROM v$version WHERE banner LIKE 'Oracle Database%' AND ROWNUM = 1")
                        result = cursor.fetchone()
                        if result:
                            print(f"\n📊 {result[0]}")

                        cursor.execute("SELECT SYSDATE FROM dual")
                        print(f"📅 {cursor.fetchone()[0]}")

                        cursor.execute("SELECT COUNT(*) FROM user_tables")
                        print(f"📋 Tables: {cursor.fetchone()[0]}")
                finally:
                    cursor.close()
            finally:
                conn.close()
            
            return True
            
        except Exception as e:
            print(f"❌ Connection or query failed: {e}")
            return False
    
    def test_cx_oracle(self, schemas: bool = False) -> bool:
        """Test connection with cx_Oracle library."""
        try:
            import cx_Oracle
        except ImportError:
            return False
        
        try:
            creds = self.mapper.get_credentials()
            
            print("\n🔌 Trying cx_Oracle...\n")
            
            dsn = cx_Oracle.makedsn(
                host=creds['host'],
                port=int(creds['port']),
                service_name=creds['service_name']
            )
            
            conn = cx_Oracle.connect(
                creds['user'],
                creds['password'],
                dsn
            )
            
            print("✅ Connected with cx_Oracle")
            
            try:
                cursor = conn.cursor()
                try:
                    if schemas:
                        self.show_accessible_schemas(cursor)
                    else:
                        cursor.execute("SELECT SYSDATE FROM dual")
                        print(f"📅 {cursor.fetchone()[0]}")
                finally:
                    cursor.close()
            finally:
                conn.close()
            
            return True
            
        except Exception as e:
            print(f"❌ cx_Oracle failed: {e}")
            return False
    
    def run(self, environment: str = 'QA', schemas: bool = False) -> bool:
        """
        Run the test.
        
        Args:
            environment: Environment to test (QA, PROD, DEV)
            schemas: Show database context and accessible table owners
            
        Returns:
            True if test passed
        """
        print("=" * 75)
        print(f"  🔗 Oracle Connection Test - {environment}")
        print("=" * 75)
        
        # Load .env
        self.load_env_file()
        
        # Setup
        if not self.setup(environment):
            return False
        
        # Show config
        if not self.show_config():
            print("\n⚠️  Some environment variables are not set!")
            return False
        
        # Test connection
        success = self.test_oracledb(schemas)
        
        if not success:
            success = self.test_cx_oracle(schemas)
        
        # Summary
        print("\n" + "=" * 75)
        if success:
            print("✅ Test passed!")
        else:
            print("❌ Test failed!")
            print("Check the errors above and verify your connection settings.")
        print("=" * 75 + "\n")
        
        return success


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Test Oracle database connection',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python test_oracle.py                 # Test QA environment
  python test_oracle.py --env prod      # Test PROD environment
  python test_oracle.py --env dev       # Test DEV environment
  python test_oracle.py --env QA_SFO --schemas  # Show accessible table owners
  python test_oracle.py --list          # List all environments
        """
    )
    
    parser.add_argument(
        '--env',
        default='QA',
        help='Environment to test (default: QA)'
    )
    parser.add_argument(
        '--list',
        action='store_true',
        help='List all configured environments'
    )
    parser.add_argument(
        '--schemas',
        action='store_true',
        help='Show database context and other schemas with accessible tables'
    )
    
    args = parser.parse_args()
    
    try:
        mapper = EnvMapper('env.mapping')
        
        if args.list:
            mapper.show_all_environments()
            return
        
        tester = OracleTestSimple()
        success = tester.run(args.env, schemas=args.schemas)
        sys.exit(0 if success else 1)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
