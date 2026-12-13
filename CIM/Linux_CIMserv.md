# Linux CIM / WBEM & SFCB Notes

## Overview
- **CIM / WBEM**: Common Information Model over Web-Based Enterprise Management (CIM-XML), typically on **HTTP `5988`** or **HTTPS `5989`**, default namespace `root/cimv2`.
- **Protocol mismatch with Windows PowerShell**: Native `Get-CimInstance` / `New-CimSession` defaults to **WS-Management (WinRM)**, whereas Linux CIM brokers (`sfcb`, OpenPegasus) speak **WBEM**. Use a WBEM client (`wbemcli`, `pywbemcli`) for WBEM endpoints.

---

## Linux Clients (`cimcli` & `wbemcli`)
```bash
# Check installed CIM tools and packages
which cimcli wbemcli cimmof cimprovider
dpkg -l | grep -iE 'pegasus|sfcb|wbem|cim|sblim|openwbem'

# wbemcli examples (quote object paths in shell)
wbemcli ecn 'http://localhost:5988/root/cimv2'
wbemcli ein 'http://localhost:5988/root/cimv2:CIM_ComputerSystem'
wbemcli ei  'http://localhost:5988/root/cimv2:CIM_ComputerSystem'

# cimcli examples
cimcli ns -l localhost:5988
cimcli nc -n root/cimv2
cimcli ei CIM_ComputerSystem -n root/cimv2
```

---

## Ubuntu / AWS Lightsail Setup
```bash
# Enable universe and install sblim-wbemcli
sudo add-apt-repository universe -y
sudo apt update
sudo apt install -y sblim-wbemcli

# Optional SBLIM SFCB broker stack
sudo apt install -y sfcb sblim-cmpi-common sblim-wbemcli sfcb-test
```
- Remember to allow required TCP ports (`5988` / `5989`) in the AWS Lightsail firewall and any host firewall if connecting remotely.

---

## Windows Client (`pywbemcli` via `pywbemtools`)
```powershell
# Install pipx and pywbemcli
python -m pip install --user pipx
python -m pipx ensurepath
pipx install pywbemtools
pywbemcli --version

# Save connection (HTTP 5988 or HTTPS 5989)
pywbemcli -s [http://<ip-addr>:5988](http://<ip-addr>:5988) -u <username> -p <password> connection save linux_wbem
pywbemcli -s [https://<ip-addr>:5989](https://<ip-addr>:5989) -u <username> -p <password> --no-verify connection save linux_wbem_ssl

# Query namespaces, classes, and instances
pywbemcli -n linux_wbem namespace list
pywbemcli -n linux_wbem class enumerate -n root/cimv2
pywbemcli -n linux_wbem -o table instance enumerate CIM_ComputerSystem -n root/cimv2
```

---

## Troubleshooting Notes
- **`[WinError 10061] No connection could be made because the target machine actively refused it`**: Nothing is listening on target port `5988` (or a firewall/NAT layer rejected it).
  - Check listening sockets: `ss -tulpn | grep -E '5988|5989'`
  - Check service and logs: `systemctl status sfcb` and `sudo journalctl -u sfcb -n 40 --no-pager`
- **`Unit tog-pegasus.service could not be found`**: `tog-pegasus` is not installed on the host; use a packaged broker such as `sfcb` if hosting WBEM on that machine.
- **Invalid control statement in `/etc/sfcb/sfcb.cfg`** (e.g., `httpsProcs:     8` on line 8): Back up `/etc/sfcb/sfcb.cfg`, comment out or remove the unsupported directive, and restart `sfcb`.