# Simplified Environment Variable Mapping - Quick Reference

## 🎯 The Problem Solved

❌ **Before:** Multiple .env files, duplicate configs, secrets in Git  
✅ **After:** Single env.mapping, developers use their own env vars, clean workflow

## 📋 What You Need

### 1. env.mapping (Shared - In Git)
```ini
[QA]
host = ORACLE_QA_HOST
port = ORACLE_QA_PORT
user = ORACLE_QA_HNL_STAT_USER
password = ORACLE_QA_HNL_STAT_PASSWORD
service_name = ORACLE_QA_SERVICE_NAME

[PROD]
host = ORACLE_PROD_HOST
...

[DEV]
# Developers customize this for local env
host = ORACLE_DEV_HOST
...
```

### 2. env_mapper.py (Shared - In Git)
Reads env.mapping and loads env vars

### 3. test_oracle.py (Shared - In Git)
Tests Oracle connection using mapper

### 4. .env or System Env Vars (Local - NOT in Git)
```powershell
# Option A: .env file
ORACLE_QA_HOST=localhost
ORACLE_QA_PORT=1521
...

# Option B: System variables
$env:ORACLE_QA_HOST = "localhost"
...

# Option C: Docker/CI secrets
ENV ORACLE_QA_HOST=production-host
```

## 🚀 Quick Start for Developers

```bash
# 1. Set your env vars (pick any method above)
$env:ORACLE_QA_HOST = "localhost"
$env:ORACLE_QA_PORT = "1521"
# ... etc

# 2. Run test
python test_oracle.py --env qa

# Done!
```

## 🔄 How It Works

```
env.mapping          Your Environment        test_oracle.py
───────────          ────────────────        ──────────────
[QA]
 host ─────→ reads ORACLE_QA_HOST  ─────→ Connects to Oracle
 user ─────→ reads ORACLE_QA_HNL_STAT_USER
```

## 👥 For Teams

| Role | File | Action |
|------|------|--------|
| **DevOps** | env.mapping | Define standard mappings for QA, PROD |
| **Developer** | .env or sys vars | Set LOCAL variables |
| **Developer** | test_oracle.py | Run test |
| **CI/CD** | test_oracle.py --env qa | Auto-test |

## 💡 Key Insight

Each developer/team can use **different env var names** - the mapping handles it!

```
Team A uses:                Team B uses:               But mapping handles both!
ORACLE_QA_HOST        vs    MY_ORACLE_HOST       →    env.mapping maps to same params
DB_PORT               vs    ORACLE_PORT          →    Both work!
```

## 📝 Common Tasks

### Test QA
```bash
python test_oracle.py --env qa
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

### Add New Environment
Edit env.mapping:
```ini
[STAGING]
host = ORACLE_STAGING_HOST
port = ORACLE_STAGING_PORT
...
```

Then run:
```bash
python test_oracle.py --env staging
```

## ✨ Benefits

✅ **Single source of truth** - env.mapping in Git  
✅ **Flexible naming** - Each team/dev uses their naming  
✅ **No secrets in Git** - Only variable names  
✅ **Team-friendly** - Easy to understand & maintain  
✅ **CI/CD ready** - Works with any secret manager  
✅ **Scalable** - Add new environments easily  

## 🔐 Security Checklist

- [ ] env.mapping in Git ✓
- [ ] .env NOT in Git (add to .gitignore) ✓
- [ ] Secrets in env vars or secrets manager ✓
- [ ] Never hardcode passwords ✓

## 📂 Final Structure

```
Migration/
├── env.mapping              ← Shared config
├── env_mapper.py            ← Shared code
├── test_oracle.py           ← Shared app
├── test-qa.ps1              ← Convenience script
├── .gitignore               ← Contains .env
├── .env                     ← Your secrets (local)
└── SIMPLE_README.md         ← This guide
```

---

**That's it! Simple, clean, and scalable.** 🎉
