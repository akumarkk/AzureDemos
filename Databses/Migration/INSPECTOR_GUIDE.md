# Oracle Database Inspector

Enhanced version of the connection tester that shows comprehensive database object information.

## 🎯 What It Does

Lists all Oracle objects in your schema:

- 📋 **Tables** - with row counts
- 👁️ **Views** - all defined views
- 🔧 **Procedures** - stored procedures
- ⚙️ **Functions** - stored functions
- 📦 **Packages** - PL/SQL packages
- 🔑 **Indexes** - table indexes
- ✓ **Constraints** - primary keys, foreign keys, unique, check
- 🔔 **Triggers** - database triggers
- 🔄 **Sequences** - sequence generators
- ~ **Synonyms** - all synonyms
- 🗄️ **Database Info** - version, time, name

## 🚀 Usage

### Basic Inspection (QA Environment)
```bash
python inspect_oracle.py
```

### Inspect Specific Environment
```bash
# Inspect PROD
python inspect_oracle.py --env prod

# Inspect DEV (local)
python inspect_oracle.py --env dev

# Inspect custom environment
python inspect_oracle.py --env staging
```

## 📊 Sample Output

```
═════════════════════════════════════════════════════════════════════════
  🔗 Oracle Database Inspector - QA
═════════════════════════════════════════════════════════════════════════

📊 Environment Variable Mapping Status:
═════════════════════════════════════════════════════════════════════════
  ✓ ORACLE_QA_HOST                                   → localhost
  ✓ ORACLE_QA_PORT                                   → 1521
  ✓ ORACLE_QA_HNL_STAT_USER                          → sys
  ✓ ORACLE_QA_HNL_STAT_PASSWORD                      → ***
  ✓ ORACLE_QA_SERVICE_NAME                           → ORCL
═════════════════════════════════════════════════════════════════════════

🔌 Connecting to Oracle Database...

✅ Connection successful!
   Host: localhost:1521
   User: sys
   Service: ORCL

═════════════════════════════════════════════════════════════════════════
  📊 DATABASE INFORMATION
═════════════════════════════════════════════════════════════════════════

📌 Database Version:
   Oracle Database 21c Enterprise Edition Release 21.0.0.0.0 - Production

⏰ Database Time: 2024-11-30 12:35:49

🗄️  Database Name: ORCL

═════════════════════════════════════════════════════════════════════════
  📋 SCHEMA OBJECTS SUMMARY
═════════════════════════════════════════════════════════════════════════

  📊 Tables                      :    42
  👁️ Views                       :    15
  🔧 Procedures                  :     8
  ⚙️  Functions                  :     5
  📦 Packages                    :     3
  🔄 Sequences                   :    12
  🔑 Indexes                     :    78
  ✓ Constraints                  :    95
  🔔 Triggers                    :     6
  ~ Synonyms                     :    20
  ⚪ Public Synonyms             :     0
  ⚪ Tablespaces                 :     0

═════════════════════════════════════════════════════════════════════════
  📋 TABLES
═════════════════════════════════════════════════════════════════════════

  Table Name                               Rows
  ────────────────────────────────────────────────
  ACCOUNTS                                 1234
  CUSTOMERS                                5678
  ORDERS                                   9012
  PRODUCTS                                 3456
  USERS                                    7890

  Total: 5 table(s)

═════════════════════════════════════════════════════════════════════════
  👁️  VIEWS
═════════════════════════════════════════════════════════════════════════

  • CUSTOMER_ORDERS_VIEW
  • SALES_SUMMARY_VIEW
  • ACTIVE_USERS_VIEW

  Total: 3 view(s)

═════════════════════════════════════════════════════════════════════════
  🔧 PROCEDURES
═════════════════════════════════════════════════════════════════════════

  • SP_INSERT_ORDER
  • SP_UPDATE_CUSTOMER
  • SP_DELETE_ACCOUNT

  Total: 3 procedure(s)

═════════════════════════════════════════════════════════════════════════
  ⚙️  FUNCTIONS
═════════════════════════════════════════════════════════════════════════

  • FN_GET_ORDER_TOTAL
  • FN_CALCULATE_DISCOUNT
  • FN_FORMAT_DATE

  Total: 3 function(s)

═════════════════════════════════════════════════════════════════════════
  🔑 INDEXES
═════════════════════════════════════════════════════════════════════════

  Index Name                        Table Name           Type      
  ─────────────────────────────────────────────────────────────────
  PK_ACCOUNTS                       ACCOUNTS             UNIQUE
  PK_CUSTOMERS                      CUSTOMERS            UNIQUE
  IDX_CUSTOMER_EMAIL                CUSTOMERS            NONUNIQUE
  IDX_ORDER_STATUS                  ORDERS               NONUNIQUE
  PK_PRODUCTS                       PRODUCTS             UNIQUE

  Total: 5 index(es)

═════════════════════════════════════════════════════════════════════════
  ✓ CONSTRAINTS
═════════════════════════════════════════════════════════════════════════

  Constraint Name              Type  Table              
  ──────────────────────────────────────────────────────
  PK_ACCOUNTS                  PK    ACCOUNTS
  PK_CUSTOMERS                 PK    CUSTOMERS
  FK_ORDER_CUSTOMER            FK    ORDERS
  FK_ORDER_PRODUCT             FK    ORDERS
  UK_CUSTOMER_EMAIL            UK    CUSTOMERS
  CK_ORDER_QUANTITY            CK    ORDERS

  Total: 6 constraint(s)

═════════════════════════════════════════════════════════════════════════
  🔔 TRIGGERS
═════════════════════════════════════════════════════════════════════════

  Trigger Name                 Table                Event          
  ────────────────────────────────────────────────────────────────
  TR_INSERT_AUDIT              ACCOUNTS             INSERT
  TR_UPDATE_AUDIT              CUSTOMERS            UPDATE
  TR_DELETE_AUDIT              ORDERS               DELETE

  Total: 3 trigger(s)

═════════════════════════════════════════════════════════════════════════
  🔄 SEQUENCES
═════════════════════════════════════════════════════════════════════════

  • SEQ_ACCOUNTS                (min: 1, max: 9999999999999999999, step: 1)
  • SEQ_CUSTOMERS               (min: 1, max: 9999999999999999999, step: 1)
  • SEQ_ORDERS                  (min: 1, max: 9999999999999999999, step: 1)

  Total: 3 sequence(s)

═════════════════════════════════════════════════════════════════════════
  ~ SYNONYMS
═════════════════════════════════════════════════════════════════════════

  Synonym Name                   Owner           Object                   
  ──────────────────────────────────────────────────────────────────────
  SYN_CUSTOMER_DATA              HR              CUSTOMER_DATA
  SYN_SALES_INFO                 SALES           SALES_INFO

  Total: 2 synonym(s)

═════════════════════════════════════════════════════════════════════════
✅ Database inspection completed successfully!
═════════════════════════════════════════════════════════════════════════
```

## 📋 Objects Displayed

### Schema Objects Summary
Quick count of all object types:
- Tables, Views, Procedures, Functions, Packages
- Sequences, Indexes, Constraints, Triggers, Synonyms
- Public Synonyms, Tablespaces

### Detailed Lists

| Object | Details Shown |
|--------|--------------|
| **Tables** | Table name, row count |
| **Views** | View name |
| **Procedures** | Procedure name |
| **Functions** | Function name |
| **Packages** | Package name |
| **Indexes** | Index name, table name, uniqueness |
| **Constraints** | Constraint name, type (PK, FK, UK, CK), table |
| **Triggers** | Trigger name, table name, triggering event |
| **Sequences** | Sequence name, min/max values, increment |
| **Synonyms** | Synonym name, owner, object name |

## 🔑 Constraint Types

| Type | Meaning |
|------|---------|
| PK | Primary Key |
| FK | Foreign Key |
| UK | Unique Key |
| CK | Check Constraint |
| R | Referential (Foreign Key) |

## 💡 Use Cases

### Verify Database Migration
Before/after migration comparison:
```bash
# Check source database
python inspect_oracle.py --env qa

# Compare with target
python inspect_oracle.py --env prod
```

### Database Documentation
Get complete object inventory:
```bash
# Export to file
python inspect_oracle.py --env qa > database_inventory.txt
```

### Quick Sanity Check
Verify all expected objects exist:
```bash
python inspect_oracle.py --env dev
```

### Team Onboarding
Show new developers the schema:
```bash
python inspect_oracle.py --env qa
```

## 🚀 Integration

### Python Integration
```python
from inspect_oracle import OracleInspector

inspector = OracleInspector()
success = inspector.run_full_inspection('QA')

if success:
    print("Database inspection complete")
```

### Shell Integration
```bash
#!/bin/bash
if python inspect_oracle.py --env qa; then
    echo "✅ Database ready"
    # Proceed with migration
else
    echo "❌ Database issues"
    exit 1
fi
```

## 🔐 Security Notes

- Requires appropriate database user permissions
- Displays user schema objects only
- No data content is displayed (only structure)
- Safe to run in production (read-only queries)

## 📊 Requirements

Same as `test_oracle.py`:
```bash
pip install -r requirements.txt
```

## 🎯 Commands

```bash
# Inspect QA
python inspect_oracle.py

# Inspect PROD
python inspect_oracle.py --env prod

# Inspect DEV
python inspect_oracle.py --env dev

# Help
python inspect_oracle.py --help
```

## ✨ Benefits

✅ Complete schema visibility  
✅ Quick object count overview  
✅ Detailed listings with metadata  
✅ Multiple environment support  
✅ Easy documentation generation  
✅ Read-only, safe to run anytime  
✅ Reuses env.mapping configuration  

---

Perfect for database documentation, migration verification, and team onboarding!
