# Linux CIM (sfcb) Troubleshooting

Diagnosing and fixing a Linux WBEM server (SBLIM sfcb) queried from Windows with `pywbemcli`.
Connection setup is in [Linux_CIMserv.md](../Linux_CIMserv.md).

## Quick health check
```powershell
pywbemcli -n linux_wbem namespace list
pywbemcli -n linux_wbem class enumerate -n root/cimv2 --no --di | Select-String Linux_
pywbemcli -n linux_wbem -o table instance enumerate Linux_OperatingSystem -n root/cimv2
```
Healthy result: `root/cimv2` is listed, the `Linux_*` classes appear, and the last command returns an instance.

---

## Symptoms and fixes

### 1. `[WinError 10061] ... actively refused it`
Nothing is listening on 5988/5989, or a firewall is blocking the port.
```bash
ss -tulpn | grep -E '5988|5989'
systemctl status sfcb
sudo journalctl -u sfcb -n 40 --no-pager
```
Open TCP 5988/5989 in the Lightsail firewall and in any host firewall.

### 2. `Error: No such option: --deep`
pywbemcli uses `--di` (`--deep-inheritance`). Without it, `class enumerate` shows only top-level classes, so `Linux_*` subclasses are hidden.
```powershell
pywbemcli -n linux_wbem class enumerate -n root/cimv2 --no --di
```

### 3. `CIM_ERR_INVALID_NAMESPACE (3)` for `root/cimv2`
sfcb creates a namespace only when classes are registered for it. A bare install has only `root/interop`, which holds broker classes such as `CIM_ObjectManager`, `CIM_Namespace`, `CIM_RegisteredProfile` and the indication classes. It has no host data.

Fix: install a provider (for example `sblim-cmpi-base`), then rebuild the repository.
```bash
apt-cache search sblim | sort
sudo apt install -y sblim-cmpi-base      # or build from source: ./configure --prefix=/usr && make && sudo make install && sudo make postinstall
ls /var/lib/sfcb/stage/mofs/             # expect root/cimv2
sudo sfcbrepos -f
sudo systemctl restart sfcb
```

### 4. `CIM_ERR_NOT_FOUND (6): Provider not found or not loadable`
The classes are registered, but sfcb can't load the provider `.so`.

> Query the `Linux_*` class, not the `CIM_*` parent (for example `Linux_OperatingSystem`, not `CIM_OperatingSystem`).

Diagnose:
```bash
echo "== registration =="; grep -B1 -A6 'Linux_OperatingSystem$' /var/lib/sfcb/registration/providerRegister
echo "== provider libs =="; sudo find / -name 'libcmpiOSBase_*.so*' 2>/dev/null
echo "== providerDirs =="; grep -i providerDirs /etc/sfcb/sfcb.cfg
echo "== ldd =="; LIB=$(sudo find / -name 'libcmpiOSBase_OperatingSystemProvider.so' 2>/dev/null | head -1); echo "$LIB"; [ -n "$LIB" ] && ldd "$LIB" | grep -iE 'not found|cmpi'
echo "== sfcb log =="; sudo journalctl -u sfcb -n 60 --no-pager | grep -iE 'provider|load|dlopen|error'
```

| Finding | Fix |
|---|---|
| Registration entry missing | `sudo make postinstall`, then `sudo sfcbrepos -f && sudo systemctl restart sfcb` |
| No `.so` files found | `sudo make install` |
| `.so` folder not in `providerDirs` | Add the folder to `providerDirs` in `/etc/sfcb/sfcb.cfg` and restart (see below) |
| `ldd` shows `not found` | Add the library folder to `/etc/ld.so.conf.d/cmpi.conf`, then `sudo ldconfig` and restart |

**The case seen here:** on Ubuntu the provider libraries install to `/usr/lib/x86_64-linux-gnu/cmpi`, but the default `providerDirs` is `/usr/lib/sfcb /usr/lib/cmpi /usr/lib`. The log shows `*** Failed to load libcmpiOSBase_OperatingSystemProvider.so`.
```bash
sudo cp /etc/sfcb/sfcb.cfg /etc/sfcb/sfcb.cfg.bak
sudo sed -i 's|^providerDirs:.*|providerDirs: /usr/lib/sfcb /usr/lib/cmpi /usr/lib/x86_64-linux-gnu/cmpi /usr/lib/x86_64-linux-gnu /usr/lib|' /etc/sfcb/sfcb.cfg
sudo systemctl restart sfcb
sudo journalctl -u sfcb -n 20 --no-pager | grep -i 'failed to load'   # expect no output
```

### 5. `Unit tog-pegasus.service could not be found`
OpenPegasus isn't installed. Use `sfcb` instead.

### 6. Invalid control statement in `/etc/sfcb/sfcb.cfg`
An example is `httpsProcs: 8` on line 8. Back up the file, comment out the unsupported directive, and restart `sfcb`.

---

## Queryable classes (sblim-cmpi-base)
| Class | Returns |
|---|---|
| `Linux_ComputerSystem` | Host name, status |
| `Linux_OperatingSystem` | OS version, uptime, memory, process count |
| `Linux_OperatingSystemStatisticalData` | CPU time and memory statistics |
| `Linux_Processor` | CPUs |
| `Linux_UnixProcess` | Running processes |
| `Linux_BaseBoard` | Motherboard (often empty on VMs) |
| `Linux_RunningOS`, `Linux_CSProcessor`, `Linux_OSProcess`, `Linux_CSBaseBoard`, `Linux_OperatingSystemStatistics` | Associations |

```powershell
pywbemcli -n linux_wbem instance count Linux_* -n root/cimv2
pywbemcli -n linux_wbem -o table instance enumerate Linux_UnixProcess -n root/cimv2 --pl Handle,Name,ParentProcessID,ExecutionState
```