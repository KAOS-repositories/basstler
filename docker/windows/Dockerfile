# escape=`

# A Windows computer for trying basstler: Python, Git for Windows with its bash, the
# GitHub CLI, and this checkout installed with everything its tests need.
#
# Windows containers run only on a Windows host, with Docker switched to Windows
# containers. From the repository's root:
#
#   docker build --file docker/windows/Dockerfile --tag basstler-windows .
#   docker run --rm basstler-windows
#
# The checkout is copied with its .git directory, whose tags give the installed package
# its release version.
ARG PYTHON_VERSION=3.13
FROM python:${PYTHON_VERSION}-windowsservercore-ltsc2022

SHELL ["powershell", "-NoProfile", "-Command", "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue';"]

# Docker drops double quotes from a command, so every string here is single-quoted.
ARG GIT_VERSION=2.47.1
RUN [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; `
    Invoke-WebRequest -OutFile git-installer.exe `
      -Uri ('https://github.com/git-for-windows/git/releases/download/v' + $env:GIT_VERSION + '.windows.1/Git-' + $env:GIT_VERSION + '-64-bit.exe'); `
    Start-Process git-installer.exe -Wait `
      -ArgumentList '/VERYSILENT', '/NORESTART', '/NOCANCEL', '/SP-', '/SUPPRESSMSGBOXES'; `
    Remove-Item git-installer.exe

ARG GITHUB_CLI_VERSION=2.63.2
RUN [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; `
    Invoke-WebRequest -OutFile gh.zip `
      -Uri ('https://github.com/cli/cli/releases/download/v' + $env:GITHUB_CLI_VERSION + '/gh_' + $env:GITHUB_CLI_VERSION + '_windows_amd64.zip'); `
    Expand-Archive gh.zip -DestinationPath 'C:\gh'; `
    Remove-Item gh.zip; `
    $machinePath = [Environment]::GetEnvironmentVariable('PATH', 'Machine'); `
    [Environment]::SetEnvironmentVariable('PATH', ($machinePath + ';C:\gh\bin'), 'Machine')

WORKDIR C:\basstler
COPY . .

# The copy belongs to another account than the one git runs as. Every distribution and
# the test runner go into the image's own interpreter, at the versions uv.lock names.
# uv links each file from its cache in the administrator's profile, which keeps that
# profile's permissions, so the interpreter's files take its directory's own again.
RUN git config --system --add safe.directory '*'; `
    python -m pip install --no-cache-dir uv; `
    $env:UV_PROJECT_ENVIRONMENT = python -c 'import sys; print(sys.prefix)'; `
    $env:UV_LINK_MODE = 'copy'; `
    uv sync --frozen --all-packages; `
    icacls $env:UV_PROJECT_ENVIRONMENT /reset /T /C /Q

# The Task Scheduler starts a task at the logon of a real account only, which the
# container's own administrator is not, and a user without administrator rights is who
# installs the service on a desktop.
RUN net user basstler /add
USER basstler

# No user is logged on in a container, so the task is registered but never runs.
CMD ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "docker\\windows\\check-local-site.ps1", "-WithoutLogon"]
