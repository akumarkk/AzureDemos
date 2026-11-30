#!/usr/bin/env python3
"""
Oracle Database Inspector
Tests Oracle connectivity and displays comprehensive database object information.
"""

import os
import sys
from pathlib import Path
from typing import Dict, Tuple, Optional, List

try:
    from dotenv import load_dotenv
    HAS_DOTENV = True
except ImportError:
    HAS_DOTENV = False

from env_mapper import EnvMapper


class OracleInspector:
    """Inspects Oracle database and lists all objects."""
    
    def __init__(self):
        self.mapper = None
        self.connection = None
        self.cursor = None
    
    def setup(self, environment: str = 'QA') -> bool:
        """Setup mapper with environment."""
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
        """Show configuration status."""
        found, missing = self.mapper.print_status()
        return missing == 0
    
    def connect_oracledb(self) -> bool:
        """Connect using oracledb library."""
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
            
            self.connection = oracledb.connect(
                user=creds['user'],
                password=creds['password'],
                dsn=dsn
            )
            
            print("✅ Connection successful!")
            print(f"   Host: {creds['host']}:{creds['port']}")
            print(f"   User: {creds['user']}")
            print(f"   Service: {creds['service_name']}")
            
            self.cursor = self.connection.cursor()
            return True
            
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
    
    def connect_cx_oracle(self) -> bool:
        """Connect using cx_Oracle library."""
        try:
            import cx_Oracle
        except ImportError:
            return False
        
        try:
            print("\n🔌 Trying cx_Oracle...\n")
            
            creds = self.mapper.get_credentials()
            
            dsn = cx_Oracle.makedsn(
                host=creds['host'],
                port=int(creds['port']),
                service_name=creds['service_name']
            )
            
            self.connection = cx_Oracle.connect(
                creds['user'],
                creds['password'],
                dsn
            )
            
            print("✅ Connected with cx_Oracle")
            self.cursor = self.connection.cursor()
            return True
            
        except Exception as e:
            print(f"❌ cx_Oracle failed: {e}")
            return False
    
    def show_database_info(self) -> None:
        """Display database information."""
        print("\n" + "="*75)
        print("  📊 DATABASE INFORMATION")
        print("="*75 + "\n")
        
        try:
            # DB Version
            self.cursor.execute(
                "SELECT * FROM v$version WHERE banner LIKE 'Oracle Database%' AND ROWNUM = 1"
            )
            result = self.cursor.fetchone()
            if result:
                print(f"📌 Database Version:\n   {result[0]}\n")
            
            # DB Time
            self.cursor.execute("SELECT SYSDATE FROM dual")
            db_time = self.cursor.fetchone()[0]
            print(f"⏰ Database Time: {db_time}\n")
            
            # DB Name
            self.cursor.execute("SELECT NAME FROM v$database")
            db_name = self.cursor.fetchone()[0]
            print(f"🗄️  Database Name: {db_name}\n")
            
        except Exception as e:
            print(f"⚠️  Could not retrieve database info: {e}\n")
    
    def show_schema_objects(self) -> None:
        """Display schema objects summary."""
        print("="*75)
        print("  📋 SCHEMA OBJECTS SUMMARY")
        print("="*75 + "\n")
        
        objects = {
            'Tables': "SELECT COUNT(*) FROM user_tables",
            'Views': "SELECT COUNT(*) FROM user_views",
            'Procedures': "SELECT COUNT(*) FROM user_procedures",
            'Functions': "SELECT COUNT(*) FROM user_functions",
            'Packages': "SELECT COUNT(*) FROM user_packages",
            'Sequences': "SELECT COUNT(*) FROM user_sequences",
            'Indexes': "SELECT COUNT(*) FROM user_indexes",
            'Constraints': "SELECT COUNT(*) FROM user_constraints",
            'Triggers': "SELECT COUNT(*) FROM user_triggers",
            'Synonyms': "SELECT COUNT(*) FROM user_synonyms",
            'Public Synonyms': "SELECT COUNT(*) FROM all_synonyms WHERE owner = 'PUBLIC'",
            'Tablespaces': "SELECT COUNT(*) FROM dba_tablespaces",
        }
        
        for obj_type, query in objects.items():
            try:
                self.cursor.execute(query)
                count = self.cursor.fetchone()[0]
                symbol = "📊" if count > 0 else "⚪"
                print(f"  {symbol} {obj_type:30} : {count:5}")
            except Exception as e:
                # Silently skip objects user doesn't have permission to query
                error_msg = str(e).lower()
                if 'insufficient privileges' in error_msg or 'table or view does not exist' in error_msg:
                    print(f"  ℹ️  {obj_type:30} : (no access)")
                else:
                    print(f"  ⚠️  {obj_type:30} : (error)")
        
        print()
    
    def show_tables(self) -> None:
        """Display all tables."""
        print("="*75)
        print("  📋 TABLES")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT table_name, num_rows FROM user_tables ORDER BY table_name"
            )
            tables = self.cursor.fetchall()
            
            if not tables:
                print("  (No tables found)\n")
                return
            
            print(f"  {'Table Name':<40} {'Rows':>10}")
            print("  " + "-"*52)
            
            for table_name, num_rows in tables:
                rows = num_rows if num_rows else 0
                print(f"  {table_name:<40} {rows:>10}")
            
            print(f"\n  Total: {len(tables)} table(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving tables: {e}\n")
    
    def show_views(self) -> None:
        """Display all views."""
        print("="*75)
        print("  👁️  VIEWS")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT view_name FROM user_views ORDER BY view_name"
            )
            views = self.cursor.fetchall()
            
            if not views:
                print("  (No views found)\n")
                return
            
            for view_name, in views:
                print(f"  • {view_name}")
            
            print(f"\n  Total: {len(views)} view(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving views: {e}\n")
    
    def show_procedures(self) -> None:
        """Display all procedures."""
        print("="*75)
        print("  🔧 PROCEDURES")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT object_name FROM user_procedures WHERE object_type = 'PROCEDURE' ORDER BY object_name"
            )
            procs = self.cursor.fetchall()
            
            if not procs:
                print("  (No procedures found)\n")
                return
            
            for proc_name, in procs:
                print(f"  • {proc_name}")
            
            print(f"\n  Total: {len(procs)} procedure(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving procedures: {e}\n")
    
    def show_functions(self) -> None:
        """Display all functions."""
        print("="*75)
        print("  ⚙️  FUNCTIONS")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT object_name FROM user_procedures WHERE object_type = 'FUNCTION' ORDER BY object_name"
            )
            funcs = self.cursor.fetchall()
            
            if not funcs:
                print("  (No functions found)\n")
                return
            
            for func_name, in funcs:
                print(f"  • {func_name}")
            
            print(f"\n  Total: {len(funcs)} function(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving functions: {e}\n")
    
    def show_packages(self) -> None:
        """Display all packages."""
        print("="*75)
        print("  📦 PACKAGES")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT object_name FROM user_procedures WHERE object_type = 'PACKAGE' ORDER BY object_name"
            )
            pkgs = self.cursor.fetchall()
            
            if not pkgs:
                print("  (No packages found)\n")
                return
            
            for pkg_name, in pkgs:
                print(f"  • {pkg_name}")
            
            print(f"\n  Total: {len(pkgs)} package(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving packages: {e}\n")
    
    def show_indexes(self) -> None:
        """Display all indexes."""
        print("="*75)
        print("  🔑 INDEXES")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT index_name, table_name, uniqueness FROM user_indexes ORDER BY index_name"
            )
            indexes = self.cursor.fetchall()
            
            if not indexes:
                print("  (No indexes found)\n")
                return
            
            print(f"  {'Index Name':<35} {'Table Name':<20} {'Type':<10}")
            print("  " + "-"*65)
            
            for idx_name, tbl_name, uniqueness in indexes:
                print(f"  {idx_name:<35} {tbl_name:<20} {uniqueness:<10}")
            
            print(f"\n  Total: {len(indexes)} index(es)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving indexes: {e}\n")
    
    def show_constraints(self) -> None:
        """Display all constraints."""
        print("="*75)
        print("  ✓ CONSTRAINTS")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT constraint_name, constraint_type, table_name FROM user_constraints ORDER BY constraint_name"
            )
            constraints = self.cursor.fetchall()
            
            if not constraints:
                print("  (No constraints found)\n")
                return
            
            print(f"  {'Constraint Name':<35} {'Type':<5} {'Table':<20}")
            print("  " + "-"*60)
            
            constraint_types = {
                'P': 'PK', 'U': 'UK', 'F': 'FK', 'C': 'CK', 'R': 'Ref'
            }
            
            for const_name, const_type, tbl_name in constraints:
                type_label = constraint_types.get(const_type, const_type)
                print(f"  {const_name:<35} {type_label:<5} {tbl_name:<20}")
            
            print(f"\n  Total: {len(constraints)} constraint(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving constraints: {e}\n")
    
    def show_triggers(self) -> None:
        """Display all triggers."""
        print("="*75)
        print("  🔔 TRIGGERS")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT trigger_name, table_name, triggering_event FROM user_triggers ORDER BY trigger_name"
            )
            triggers = self.cursor.fetchall()
            
            if not triggers:
                print("  (No triggers found)\n")
                return
            
            print(f"  {'Trigger Name':<35} {'Table':<20} {'Event':<15}")
            print("  " + "-"*70)
            
            for trig_name, tbl_name, event in triggers:
                print(f"  {trig_name:<35} {tbl_name:<20} {event:<15}")
            
            print(f"\n  Total: {len(triggers)} trigger(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving triggers: {e}\n")
    
    def show_sequences(self) -> None:
        """Display all sequences."""
        print("="*75)
        print("  🔄 SEQUENCES")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT sequence_name, min_value, max_value, increment_by FROM user_sequences ORDER BY sequence_name"
            )
            sequences = self.cursor.fetchall()
            
            if not sequences:
                print("  (No sequences found)\n")
                return
            
            for seq_name, min_val, max_val, incr in sequences:
                print(f"  • {seq_name:<35} (min: {min_val}, max: {max_val}, step: {incr})")
            
            print(f"\n  Total: {len(sequences)} sequence(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving sequences: {e}\n")
    
    def show_synonyms(self) -> None:
        """Display all synonyms."""
        print("="*75)
        print("  ~ SYNONYMS")
        print("="*75 + "\n")
        
        try:
            self.cursor.execute(
                "SELECT synonym_name, table_owner, table_name FROM user_synonyms ORDER BY synonym_name"
            )
            synonyms = self.cursor.fetchall()
            
            if not synonyms:
                print("  (No synonyms found)\n")
                return
            
            print(f"  {'Synonym Name':<30} {'Owner':<15} {'Object':<25}")
            print("  " + "-"*70)
            
            for syn_name, owner, table_name in synonyms:
                print(f"  {syn_name:<30} {owner:<15} {table_name:<25}")
            
            print(f"\n  Total: {len(synonyms)} synonym(s)\n")
            
        except Exception as e:
            print(f"  ⚠️  Error retrieving synonyms: {e}\n")
    
    def run_full_inspection(self, environment: str = 'QA') -> bool:
        """Run full database inspection."""
        print("="*75)
        print(f"  🔗 Oracle Database Inspector - {environment}")
        print("="*75)
        
        # Load .env
        self.load_env_file()
        
        # Setup
        if not self.setup(environment):
            return False
        
        # Show config
        if not self.show_config():
            print("\n⚠️  Some environment variables are not set!")
            return False
        
        # Connect
        success = self.connect_oracledb()
        if not success:
            success = self.connect_cx_oracle()
        
        if not success:
            return False
        
        # Display information
        self.show_database_info()
        self.show_schema_objects()
        self.show_tables()
        self.show_views()
        self.show_procedures()
        self.show_functions()
        self.show_packages()
        self.show_indexes()
        self.show_constraints()
        self.show_triggers()
        self.show_sequences()
        self.show_synonyms()
        
        # Summary
        print("="*75)
        print("✅ Database inspection completed successfully!")
        print("="*75 + "\n")
        
        return True
    
    def close(self) -> None:
        """Close database connection."""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
    
    def __del__(self):
        """Cleanup on deletion."""
        self.close()


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Inspect Oracle database schema objects',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python inspect_oracle.py                 # Inspect QA environment
  python inspect_oracle.py --env prod      # Inspect PROD environment
  python inspect_oracle.py --env dev       # Inspect DEV environment
        """
    )
    
    parser.add_argument(
        '--env',
        default='QA',
        help='Environment to inspect (default: QA)'
    )
    
    args = parser.parse_args()
    
    try:
        inspector = OracleInspector()
        success = inspector.run_full_inspection(args.env)
        sys.exit(0 if success else 1)
        
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
