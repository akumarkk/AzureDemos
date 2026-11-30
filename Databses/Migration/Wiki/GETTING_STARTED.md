# 🎉 Oracle Connection Tester - Clean & Simple Setup

Your Oracle database connection testing suite is ready!

## 📦 What You Have

| File | Purpose | Shared? |
|------|---------|---------|
| **env_mapper.py** | Python module that reads env.mapping & loads credentials | ✅ Yes (Git) |
| **test_oracle.py** | Main application - tests Oracle connection | ✅ Yes (Git) |
| **env.mapping** | Config file: maps your env var names to Oracle parameters | ✅ Yes (Git) |
| **requirements.txt** | Python dependencies | ✅ Yes (Git) |
| **.env** | Your local credentials (optional) | ❌ No (.gitignored) |
| **.gitignore** | Git configuration | ✅ Yes (Git) |
| **README.md** | Comprehensive guide | ✅ Yes (Git) |

## 🚀 Quick Start (5 minutes)

### Step 1: Install
```bash
pip install -r requirements.txt
```

### Step 2: Set Environment Variables

Pick ONE method:

**A) System Variables (Recommended - Persistent)**
```powershell
[Environment]::SetEnvironmentVariable("ORACLE_QA_HOST", "localhost", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_PORT", "1521", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_HNL_STAT_USER", "sys", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_HNL_STAT_PASSWORD", "password", "Machine")
[Environment]::SetEnvironmentVariable("ORACLE_QA_SERVICE_NAME", "ORCL", "Machine")
```

**B) .env File (Local Only)**
```bash
echo "ORACLE_QA_HOST=localhost" > .env
echo "ORACLE_QA_PORT=1521" >> .env
echo "ORACLE_QA_HNL_STAT_USER=sys" >> .env
echo "ORACLE_QA_HNL_STAT_PASSWORD=password" >> .env
echo "ORACLE_QA_SERVICE_NAME=ORCL" >> .env
```

**C) PowerShell Session (Temporary)**
```powershell
$env:ORACLE_QA_HOST = "localhost"
$env:ORACLE_QA_PORT = "1521"
$env:ORACLE_QA_HNL_STAT_USER = "sys"
$env:ORACLE_QA_HNL_STAT_PASSWORD = "password"
$env:ORACLE_QA_SERVICE_NAME = "ORCL"
```

### Step 3: Test
```bash
python test_oracle.py --env qa
```

## ✨ One-Liner Test

After installing & setting env vars:
```bash
python test_oracle.py --env qa
```

That's it! 🎯

## 📋 Commands

```bash
# Test QA
python test_oracle.py --env qa

# Test PROD
python test_oracle.py --env prod

# Test LOCAL (DEV)
python test_oracle.py --env dev

# List all environments
python test_oracle.py --list

# Show help
python test_oracle.py --help
```

## 🔄 How It Works

```
env.mapping (config)          Your Env Vars              test_oracle.py
─────────────────            ──────────────             ──────────────

[QA]
 host ← ORACLE_QA_HOST  ←  $env:ORACLE_QA_HOST  ←  You set this!
 port ← ORACLE_QA_PORT      $env:ORACLE_QA_PORT      Anywhere:
 user ← ORACLE_QA_...       $env:ORACLE_QA_...       - System vars
 pass ← ORACLE_QA_...       $env:ORACLE_QA_...       - .env file
 svc  ← ORACLE_QA_...       $env:ORACLE_QA_...       - CI secrets
```

Application automatically reads env vars using mapping!

## 👥 For Your Team

### DevOps/Infrastructure
1. Define mappings in `env.mapping` ✅
2. Set env vars in production/CI ✅
3. Done!

### Developers
```bash
# 1. Install
pip install -r requirements.txt

# 2. Set YOUR local env vars
$env:ORACLE_QA_HOST = "your-host"
...

# 3. Test
python test_oracle.py --env qa
```

No more sharing .env files! Everyone uses their own.

## 🔧 Customize for Your Team

**Edit `env.mapping` to add your environment:**

```ini
[MY_CUSTOM_ENV]
host = YOUR_HOST_VAR_NAME
port = YOUR_PORT_VAR_NAME
user = YOUR_USER_VAR_NAME
password = YOUR_PASSWORD_VAR_NAME
service_name = YOUR_SERVICE_VAR_NAME
```

Then run:
```bash
python test_oracle.py --env my_custom_env
```

## ✅ Verification

Test that everything works:

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set test env vars
$env:ORACLE_QA_HOST = "localhost"
$env:ORACLE_QA_PORT = "1521"
$env:ORACLE_QA_HNL_STAT_USER = "sys"
$env:ORACLE_QA_HNL_STAT_PASSWORD = "test"
$env:ORACLE_QA_SERVICE_NAME = "ORCL"

# 3. Run test
python test_oracle.py --env qa

# Expected output:
# 🔗 Oracle Connection Test - QA
# ✅ Connection successful!
# ... database info ...
```

## 🔐 Security

✅ **env.mapping** - In Git (only variable names)  
✅ **.env** - Git-ignored (your secrets stay local)  
✅ **System vars** - Protected by OS  
✅ **CI secrets** - Managed by secrets manager  

**Golden Rule:** Never commit passwords or .env files!

## 📚 Documentation

- **README.md** - Full guide with examples
- **QUICK_REFERENCE.md** - Quick lookup
- **env.mapping** - Inline comments
- **Code comments** - In env_mapper.py and test_oracle.py

## 🎯 Clean, Simple, Scalable

✅ **Single config file** (env.mapping)  
✅ **Multiple environments** (QA, PROD, DEV, etc.)  
✅ **Flexible naming** (each dev uses their own var names)  
✅ **No duplicate files** (one source of truth)  
✅ **Team-friendly** (easy to understand)  
✅ **CI/CD ready** (works with secrets managers)  

---

**You're all set!** Start testing Oracle connections right away. 🚀
