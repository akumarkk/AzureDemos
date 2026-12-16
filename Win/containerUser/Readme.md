###### info
```
{
  "user": "1990A5709B2B\\ContainerUser",
  "windowsIdentity": "1990A5709B2B\\ContainerUser",
  "isPrivilegedProcess": true,
  "machineName": "1990A5709B2B",
  "processId": 2300,
  "processPath": "c:\\windows\\system32\\inetsrv\\w3wp.exe",
  "assemblyName": "DelayAppweb",
  "assemblyVersion": "1.0.0.0",
  "informationalVersion": "1.0.0",
  "frameworkDescription": ".NET 10.0.16",
  "osDescription": "Microsoft Windows 10.0.26100"
}
```

### Windows container users

Examples of images configured to use `ContainerUser` (not an exhaustive list):

| Image | Example tag |
| --- | --- |
| [Windows Nano Server](https://mcr.microsoft.com/v2/windows/nanoserver/manifests/ltsc2025-amd64) | `mcr.microsoft.com/windows/nanoserver:ltsc2025-amd64` |
| [.NET Runtime on Nano Server](https://github.com/dotnet/dotnet-docker/blob/main/src/runtime/10.0/nanoserver-ltsc2025/amd64/Dockerfile) | `mcr.microsoft.com/dotnet/runtime:10.0.16-nanoserver-ltsc2025` |
| [ASP.NET Core Runtime on Nano Server](https://github.com/dotnet/dotnet-docker/blob/main/src/aspnet/10.0/nanoserver-ltsc2025/amd64/Dockerfile) | `mcr.microsoft.com/dotnet/aspnet:10.0.16-nanoserver-ltsc2025` |

- The default user and available accounts depend on the exact image and tag,
  including any .NET or IIS image layered on a Windows base image. Check an
  image's configured default with `docker image inspect --format '{{.Config.User}}' IMAGE`.
- `ContainerAdministrator` is an administrative container account.
  `ContainerUser` is commonly used as a non-administrative account, but do not
  assume it exists in every image. In this
  `windows/servercore/iis:windowsservercore-ltsc2025` build, the Dockerfile
  creates a local account with that name.
- The Dockerfile keeps the IIS container's default startup identity and
  configures `DefaultAppPool` to use the newly created `ContainerUser`.
  The `/info` endpoint reports the identity of the application process after
  the image is rebuilt and the container is recreated.
- The sample above reports `isPrivilegedProcess: true`; the account name alone
  does not establish its effective privileges. Inspect the running process's
  token and group memberships before treating it as least-privileged.

See Microsoft's [Windows container base images](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-base-images) and
[container user guidance](https://techcommunity.microsoft.com/blog/itopstalkblog/how-to-change-the-user-account-for-windows-containers/3601571).