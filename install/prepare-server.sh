#!/usr/bin/env bash
# Prepares a fresh rented server (Debian 12/13, Ubuntu 22.04/24.04) for kindly. Run it once, as root:
#
#     bash prepare-server.sh
#
# What it does, each step only if it is not done yet:
#   1. installs the system's pending updates and switches on automatic security updates,
#   2. installs Docker from Docker's own package source, and curl, gnupg, cron,
#   3. makes a user "kindly" who may use Docker, and gives it the SSH keys root has,
#   4. adds memory on disk (swap, 2 GB) if the server has less than 3 GB,
#   5. closes the firewall for everything but SSH, 80 and 443,
#   6. allows signing in by SSH with keys only, if the user "kindly" has a key (never otherwise:
#      nobody is locked out).
# It changes nothing else, asks nothing and can be run again. After it: sign in as "kindly" and run install.sh.
#
# Other user name:  KINDLY_USER=name bash prepare-server.sh
set -euo pipefail

user=${KINDLY_USER:-kindly}
ok() { printf 'OK    %s\n' "$1"; }
note() { printf 'NOTE  %s\n' "$1"; }
die() { printf 'ERROR %s\n' "$1" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "Run this as root (or with sudo)."
[ -r /etc/os-release ] || die "This is no Debian or Ubuntu system."
# shellcheck disable=SC1091
. /etc/os-release
case "${ID:-}" in
  debian | ubuntu) ;;
  *) die "This script knows Debian and Ubuntu only; this is ${PRETTY_NAME:-something else}." ;;
esac
export DEBIAN_FRONTEND=noninteractive
quiet() { "$@" >/dev/null 2>&1 || { printf 'ERROR this command failed: %s\n' "$*" >&2; exit 1; }; }

# 1. updates
quiet apt-get update
quiet apt-get -y -o Dpkg::Options::=--force-confold upgrade
quiet apt-get -y install ca-certificates curl gnupg cron ufw unattended-upgrades
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
ok "system up to date, automatic security updates on"

# 2. Docker, from Docker's own package source (https://docs.docker.com/engine/install/)
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  ok "Docker is installed already"
else
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID $VERSION_CODENAME stable" \
    > /etc/apt/sources.list.d/docker.list
  quiet apt-get update
  quiet apt-get -y install docker-ce docker-ce-cli containerd.io docker-compose-plugin
  ok "Docker installed"
fi
quiet systemctl enable --now docker
quiet systemctl enable --now cron

# 3. the user kindly runs as
if id "$user" >/dev/null 2>&1; then
  ok "user $user exists"
else
  quiet adduser --disabled-password --gecos "" "$user"
  ok "user $user made (no password: sign-in by SSH key only)"
fi
quiet usermod -aG docker "$user"
home=$(getent passwd "$user" | cut -d: -f6)
if [ ! -s "$home/.ssh/authorized_keys" ]; then
  # the keys of whoever runs this: root, or the user who called sudo
  from=/root/.ssh/authorized_keys
  if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ]; then
    from="$(getent passwd "$SUDO_USER" | cut -d: -f6)/.ssh/authorized_keys"
  fi
  if [ -s "$from" ]; then
    install -d -m 700 -o "$user" -g "$user" "$home/.ssh"
    install -m 600 -o "$user" -g "$user" "$from" "$home/.ssh/authorized_keys"
    ok "user $user can sign in with the SSH keys from $from"
  fi
fi
keys=false
[ -s "$home/.ssh/authorized_keys" ] && keys=true
# Whoever runs this keeps a way in as well: without a key of their own, passwords stay allowed.
mine=/root
if [ -n "${SUDO_USER:-}" ]; then mine=$(getent passwd "$SUDO_USER" | cut -d: -f6); fi
[ -s "$mine/.ssh/authorized_keys" ] || mine=""
$keys || note "user $user has no SSH key yet: put one into $home/.ssh/authorized_keys, then run this again"

# 4. swap, for small servers
memory=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if [ "$memory" -lt 3000 ] && [ "$(swapon --noheadings | wc -l)" = 0 ] && [ ! -e /swapfile ]; then
  if fallocate -l 2G /swapfile 2>/dev/null && chmod 600 /swapfile && mkswap /swapfile >/dev/null 2>&1 && swapon /swapfile 2>/dev/null; then
    echo "/swapfile none swap sw 0 0" >> /etc/fstab
    ok "2 GB of swap added (the server has $memory MB of memory)"
  else
    rm -f /swapfile
    note "could not add swap; kindly runs without it, but may be slow with $memory MB of memory"
  fi
fi

# 5. firewall: SSH (on every port it really listens on), 80 and 443
ports=$(sshd -T 2>/dev/null | awk '$1 == "port" {print $2}' | sort -un | tr '\n' ' ')
ports=${ports:-22 }
for port in $ports; do quiet ufw allow "$port/tcp"; done
quiet ufw allow 80/tcp
quiet ufw allow 443/tcp
quiet ufw allow 443/udp
quiet ufw --force enable
ok "firewall on: open are SSH (${ports% }), 80 and 443"

# 6. SSH with keys only, and only if that cannot lock anybody out
if $keys && [ -n "$mine" ]; then
  printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\n' > /etc/ssh/sshd_config.d/00-kindly.conf
  # root: from "with password" to "with key only", never looser than it was (a server may forbid root already)
  if grep -qix 'permitrootlogin yes' <<< "$(sshd -T 2>/dev/null)"; then
    printf 'PermitRootLogin prohibit-password\n' >> /etc/ssh/sshd_config.d/00-kindly.conf
  fi
  if sshd -t 2>/dev/null; then
    systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
    ok "SSH accepts keys only (no passwords)"
  else
    rm -f /etc/ssh/sshd_config.d/00-kindly.conf
    note "SSH settings left as they were (the new ones did not pass the check)"
  fi
else
  note "SSH still accepts passwords, because $user or the account you signed in with has no key yet"
fi

printf '\nREADY. Next: sign in as %s and run install.sh.\n' "$user"
