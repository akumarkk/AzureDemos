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
    
    def test_oracledb(self) -> bool:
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
            
            # Quick queries
            cursor = conn.cursor()
            
            # DB version
            cursor.execute("SELECT * FROM v$version WHERE banner LIKE 'Oracle Database%' AND ROWNUM = 1")
            result = cursor.fetchone()
            if result:
                print(f"\n📊 {result[0]}")
            
            # DB time
            cursor.execute("SELECT SYSDATE FROM dual")
            print(f"📅 {cursor.fetchone()[0]}")
            
            # Schema info
            cursor.execute("SELECT COUNT(*) FROM user_tables")
            print(f"📋 Tables: {cursor.fetchone()[0]}")
            
            cursor.close()
            conn.close()
            
            return True
            
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
    
    def test_cx_oracle(self) -> bool:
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
            
            cursor = conn.cursor()
            cursor.execute("SELECT SYSDATE FROM dual")
            print(f"📅 {cursor.fetchone()[0]}")
            
            cursor.close()
            conn.close()
            
            return True
            
        except Exception as e:
            print(f"❌ cx_Oracle failed: {e}")
            return False
    
    def run(self, environment: str = 'QA') -> bool:
        """
        Run the test.
        
        Args:
            environment: Environment to test (QA, PROD, DEV)
            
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
        success = self.test_oracledb()
        
        if not success:
            success = self.test_cx_oracle()
        
        # Summary
        print("\n" + "=" * 75)
        if success:
            print("✅ Test passed!")
        else:
            print("❌ Test failed!")
            print("Install: pip install oracledb")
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
    
    args = parser.parse_args()
    
    try:
        mapper = EnvMapper('env.mapping')
        
        if args.list:
            mapper.show_all_environments()
            return
        
        tester = OracleTestSimple()
        success = tester.run(args.env)
        sys.exit(0 if success else 1)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
