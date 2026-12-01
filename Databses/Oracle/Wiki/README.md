# Oracle Database Connection Tester

Simple, clean environment variable mapping for testing Oracle database connectivity.

## 📦 What's Included

| File | Purpose |
|------|---------|
| `env_mapper.py` | Python module: reads env.mapping and loads credentials |
| `test_oracle.py` | Main application: tests Oracle connection |
| `env.mapping` | Configuration: maps your env var names to Oracle parameters |
| `requirements.txt` | Python dependencies |
| `.env` | Optional: local credentials (Git-ignored) |
| `.gitignore` | Git configuration |

## 🎯 Key Concept

**One `env.mapping` file** that defines **how to map** your environment variables to Oracle connection parameters. Each developer/team uses their own env var names—the mapping handles it automatically.

```
Your env vars              env.mapping (config)      Oracle Connection
────────────             ──────────────────         ────────────────
ORACLE_QA_HOST    ──→    host ← ORACLE_QA_HOST    ──→ Connects to Oracle
ORACLE_QA_PORT    ──→    port ← ORACLE_QA_PORT
ORACLE_QA_USER    ──→    user ← ORACLE_QA_HNL_STAT_USER
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Environment Variables

**Pick ONE method:**

**Option A: System Environment Variables (Recommended)**
```powershell
# Windows PowerShell (admin)
[Environment]::SetEnvironmentVariable("ORACLE_QA_HOST", "localhost", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_PORT", "1521", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_HNL_STAT_USER", "sys", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_HNL_STAT_PASSWORD", "password", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_SERVICE_NAME", "ORCL", "Machine")
```

**Option B: .env File**
```bash
# Create .env
cat > .env << EOF
ORACLE_QA_HOST=localhost
ORACLE_QA_PORT=1521
ORACLE_QA_HNL_STAT_USER=sys
ORACLE_QA_HNL_STAT_PASSWORD=password
ORACLE_QA_SERVICE_NAME=ORCL
EOF
```

**Option C: PowerShell Session**
```powershell
$env:ORACLE_QA_HOST = "localhost"
$env:ORACLE_QA_PORT = "1521"
$env:ORACLE_QA_HNL_STAT_USER = "sys"
$env:ORACLE_QA_HNL_STAT_PASSWORD = "password"
$env:ORACLE_QA_SERVICE_NAME = "ORCL"
```

### 3. Test Connection

```bash
# Install dependencies
pip install -r requirements.txt

# Test QA environment
python test_oracle.py --env qa

# Test PROD environment
python test_oracle.py --env prod

# Test DEV (local) environment
python test_oracle.py --env dev

# List all configured environments
python test_oracle.py --list
```

## 📋 Configuration: env.mapping

The `env.mapping` file defines environment sections and their variable mappings.

### Format

```ini
[ENVIRONMENT_NAME]
parameter = YOUR_ENV_VAR_NAME
```

### Example: QA Environment

```ini
[QA]
host = ORACLE_QA_HOST
port = ORACLE_QA_PORT
user = ORACLE_QA_HNL_STAT_USER
password = ORACLE_QA_HNL_STAT_PASSWORD
service_name = ORACLE_QA_SERVICE_NAME
```

Application reads these env vars from your system/PowerShell/Docker.

### For Each Developer

Customize your local mapping in `env.mapping`:

```ini
[DEV]
# Your local variable names (can be different from QA/PROD)
host = MY_LOCAL_DB_HOST
port = MY_LOCAL_DB_PORT
user = MY_LOCAL_DB_USER
password = MY_LOCAL_DB_PASSWORD
service_name = MY_LOCAL_DB_SERVICE
```

Then set these in your environment:
```powershell
$env:MY_LOCAL_DB_HOST = "localhost"
$env:MY_LOCAL_DB_PORT = "1521"
$env:MY_LOCAL_DB_USER = "scott"
$env:MY_LOCAL_DB_PASSWORD = "tiger"
$env:MY_LOCAL_DB_SERVICE = "XE"
```

Test:
```bash
python test_oracle.py --env dev
```

## 💻 Usage Examples

### Test QA
```bash
python test_oracle.py --env qa
```

Expected output:
```
===========================================================================
  🔗 Oracle Connection Test - QA
===========================================================================

📊 Environment Variable Mapping Status:
===========================================================================
  ✓ ORACLE_QA_HOST                                   → localhost
  ✓ ORACLE_QA_PORT                                   → 1521
  ✓ ORACLE_QA_HNL_STAT_USER                          → sys
  ✓ ORACLE_QA_HNL_STAT_PASSWORD                      → ***
  ✓ ORACLE_QA_SERVICE_NAME                           → ORCL
===========================================================================

🔌 Connecting to Oracle Database...

✅ Connection successful!
   Host: localhost:1521
   User: sys
   Service: ORCL

📊 Oracle Database 21c Enterprise Edition Release 21.0.0.0.0 - Production
📅 2024-11-30 11:35:49.123456
📋 Tables: 42

===========================================================================
✅ Test passed!
===========================================================================
```

### Test PROD
```bash
python test_oracle.py --env prod
```

### Test LOCAL (DEV)
```bash
python test_oracle.py --env dev
```

### List All Environments
```bash
python test_oracle.py --list
```

Output:
```
📋 Available Environments:
===========================================================================

  [QA]
    host                 ← ORACLE_QA_HOST
    port                 ← ORACLE_QA_PORT
    user                 ← ORACLE_QA_HNL_STAT_USER
    password             ← ORACLE_QA_HNL_STAT_PASSWORD
    service_name         ← ORACLE_QA_SERVICE_NAME

  [PROD]
    host                 ← ORACLE_PROD_HOST
    port                 ← ORACLE_PROD_PORT
    user                 ← ORACLE_PROD_HNL_STAT_USER
    password             ← ORACLE_PROD_HNL_STAT_PASSWORD
    service_name         ← ORACLE_PROD_SERVICE_NAME

  [DEV]
    host                 ← MY_LOCAL_DB_HOST
    port                 ← MY_LOCAL_DB_PORT
    user                 ← MY_LOCAL_DB_USER
    password             ← MY_LOCAL_DB_PASSWORD
    service_name         ← MY_LOCAL_DB_SERVICE

===========================================================================
```

## 👥 Team Workflow

### For DevOps/Infrastructure Team
1. Define standard mappings in `env.mapping` for QA, PROD
2. Set environment variables in your infrastructure/CI/Docker
3. Done! Developers can now test connectivity

### For Developers
1. Set YOUR local environment variables (using your naming)
2. Run: `python test_oracle.py --env dev`
3. Done!

### For CI/CD Pipeline
```bash
# Inject secrets from secrets manager
export ORACLE_QA_HOST=${{ secrets.DB_HOST }}
export ORACLE_QA_PORT=${{ secrets.DB_PORT }}
# ... etc

# Run test
pip install -r requirements.txt
python test_oracle.py --env qa
```

## 🔄 How It Works Internally

1. **User runs:** `python test_oracle.py --env qa`
2. **Script loads:** `env.mapping` file
3. **Script looks up:** `[QA]` section → gets mapping dict
4. **Script reads:** System environment variables using mapping
5. **Script connects:** To Oracle using read credentials
6. **Script displays:** Connection status & database info

```python
# Example code
from env_mapper import EnvMapper

mapper = EnvMapper('env.mapping')     # Load config
mapper.load_mapping('QA')             # Get QA section
creds = mapper.get_credentials()      # Read ORACLE_QA_* env vars

# creds = {
#   'host': 'localhost',
#   'port': '1521',
#   'user': 'sys',
#   'password': 'password',
#   'service_name': 'ORCL'
# }
```

## 🔐 Security

✅ **env.mapping in Git** - Only variable names, never secrets  
✅ **.env file Git-ignored** - Won't accidentally commit credentials  
✅ **System env vars** - Stored in OS environment, not files  
✅ **CI/CD secrets** - Injected by secrets manager  

**Production Checklist:**
- [ ] Use secrets manager (AWS Secrets Manager, Azure Key Vault, etc.)
- [ ] Never hardcode passwords
- [ ] Never commit .env files
- [ ] Rotate credentials regularly

## 🐛 Troubleshooting

### "Mapping file not found: env.mapping"
Make sure `env.mapping` exists in current directory.

### "Environment 'qa' not found"
Check `env.mapping` has `[QA]` section.

### "Missing environment variables: ORACLE_QA_HOST"
Set the env var or update mapping:
```powershell
$env:ORACLE_QA_HOST = "your-host"
python test_oracle.py --env qa
```

### "oracledb not installed"
```bash
pip install -r requirements.txt
```

### "Connection refused / ORA-12514"
- Verify host and port
- Check Oracle listener running
- Confirm service name

### "ORA-01017: invalid username/password"
- Verify credentials
- Check user is not locked
- Test with sqlplus first

## 🧑‍💻 For Developers: Customize Your Local Setup

**Edit `env.mapping` - customize [DEV] section:**

```ini
[DEV]
# Use your preferred env var naming
host = DB_HOST
port = DB_PORT
user = DB_USER
password = DB_PASSWORD
service_name = DB_SERVICE
```

**Set your env vars:**

```powershell
$env:DB_HOST = "localhost"
$env:DB_PORT = "1521"
$env:DB_USER = "scott"
$env:DB_PASSWORD = "tiger"
$env:DB_SERVICE = "XE"
```

**Test:**

```bash
python test_oracle.py --env dev
```

## 📚 Python Usage

Use in your own Python applications:

```python
from env_mapper import EnvMapper

# Create mapper and load QA environment
mapper = EnvMapper('env.mapping')
mapper.load_mapping('QA')

# Get credentials
try:
    creds = mapper.get_credentials()
    print(f"Connecting to {creds['host']}:{creds['port']}")
    
    # Use credentials to connect to Oracle
    # ...
    
except ValueError as e:
    print(f"Error: {e}")
```

## 📂 File Structure

```
Migration/
├── env_mapper.py              # Mapping module
├── test_oracle.py             # Test application
├── env.mapping                # Configuration (shared)
├── requirements.txt           # Python dependencies
├── .env                       # Local credentials (Git-ignored)
├── .gitignore                 # Git configuration
├── README.md                  # This file
└── QUICK_REFERENCE.md         # Quick reference guide
```

## 🎓 Key Concepts

| Term | Meaning |
|------|---------|
| **env.mapping** | Config file that defines parameter → env var mappings |
| **Environment** | Section in env.mapping (QA, PROD, DEV) |
| **Parameter** | Standard name (host, port, user, password, service_name) |
| **Env Var** | Your actual system/PowerShell variable |
| **Mapping** | Connection between parameter and env var |

## ✨ Benefits

✅ **Single config file** - All environments in one place  
✅ **Flexible naming** - Each dev/team uses their own env var names  
✅ **No secrets in Git** - Only variable names shared  
✅ **Team-friendly** - Easy to understand & maintain  
✅ **CI/CD ready** - Works with any secret manager  
✅ **Scalable** - Add new environments easily  
✅ **DRY principle** - Don't repeat yourself  

## 🚀 Next Steps

1. ✅ Install dependencies: `pip install -r requirements.txt`
2. ✅ Set environment variables (pick one method above)
3. ✅ Test connection: `python test_oracle.py --env qa`
4. ✅ Share this repo with your team
5. ✅ Developers customize their local `[DEV]` section
6. ✅ No more duplicate .env files!

---

**Questions?** See QUICK_REFERENCE.md or check code comments in env_mapper.py and test_oracle.py.
