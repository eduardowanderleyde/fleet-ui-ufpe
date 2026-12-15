#!/usr/bin/env bash
# Prepara o socket_vmnet (bridged no Wi-Fi en0), /private/etc/sudoers.d/lima
# e ~/.lima/fleet-cin.yaml no macOS para rodar o Fleet UI contra o TurtleBot4 real.
#
# Pré-requisitos:
#   brew install socket_vmnet
#   limactl instalado (Homebrew `brew install lima` ou binário oficial em ~/.local/bin)
#
# Uso:
#   sudo bash docs/ufpe/mac_vm/setup_socket_vmnet.sh
set -euo pipefail

if [ "$(uname -s)" != "Darwin" ]; then
  echo "Erro: este script é só para macOS." >&2
  exit 1
fi

if [ "$(id -u)" -ne 0 ]; then
  echo "Erro: rode com sudo: sudo bash $0" >&2
  exit 1
fi

REAL_USER="${SUDO_USER:-$(logname)}"
REAL_HOME="$(dscl . -read "/Users/$REAL_USER" NFSHomeDirectory | awk '{print $2}')"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/../../.." && pwd)"
IFACE="${LIMA_BRIDGED_IFACE:-en0}"

BREW_PREFIX="/opt/homebrew"
[ -d "$BREW_PREFIX" ] || BREW_PREFIX="/usr/local"

SOCKET_VMNET_SRC="${SOCKET_VMNET_SRC:-$BREW_PREFIX/opt/socket_vmnet/bin/socket_vmnet}"
if [ ! -x "$SOCKET_VMNET_SRC" ]; then
  echo "Erro: socket_vmnet não encontrado em $SOCKET_VMNET_SRC" >&2
  echo "Instale antes: brew install socket_vmnet" >&2
  exit 1
fi

LIMACTL_BIN=""
for candidate in "$REAL_HOME/.local/bin/limactl" "$BREW_PREFIX/bin/limactl" /usr/local/bin/limactl; do
  if [ -x "$candidate" ]; then
    LIMACTL_BIN="$candidate"
    break
  fi
done
if [ -z "$LIMACTL_BIN" ]; then
  echo "Erro: limactl não encontrado (instale Lima antes)." >&2
  exit 1
fi

echo "==> Instalando socket_vmnet em /opt/socket_vmnet/bin/socket_vmnet (root:wheel)..."
mkdir -p /opt/socket_vmnet/bin
cp "$SOCKET_VMNET_SRC" /opt/socket_vmnet/bin/socket_vmnet
chown -R root:wheel /opt/socket_vmnet
chmod 755 /opt/socket_vmnet /opt/socket_vmnet/bin /opt/socket_vmnet/bin/socket_vmnet

echo "==> Preparando $REAL_HOME/.lima/_config/networks.yaml (bridged em $IFACE)..."
sudo -u "$REAL_USER" mkdir -p "$REAL_HOME/.lima/_config" /tmp/fleet_dds
cat > "$REAL_HOME/.lima/_config/networks.yaml" <<EOF
paths:
  socketVMNet: "/opt/socket_vmnet/bin/socket_vmnet"
  varRun: /private/var/run/lima
  sudoers: /private/etc/sudoers.d/lima

group: admin

networks:
  user-v2:
    mode: user-v2
    gateway: 192.168.104.1
    netmask: 255.255.255.0
  shared:
    mode: shared
    gateway: 192.168.105.1
    dhcpEnd: 192.168.105.254
    netmask: 255.255.255.0
  bridged:
    mode: bridged
    interface: $IFACE
  host:
    mode: host
    gateway: 192.168.106.1
    dhcpEnd: 192.168.106.254
    netmask: 255.255.255.0
EOF
chown "$REAL_USER":staff "$REAL_HOME/.lima/_config/networks.yaml"

echo "==> Gerando $REAL_HOME/.lima/fleet-cin.yaml para $REPO_DIR..."
sed "s|__REPO_DIR__|$REPO_DIR|g" "$SCRIPT_DIR/fleet-cin.yaml.tmpl" > "$REAL_HOME/.lima/fleet-cin.yaml"
chown "$REAL_USER":staff "$REAL_HOME/.lima/fleet-cin.yaml"

echo "==> Instalando /private/etc/sudoers.d/lima..."
sudo -u "$REAL_USER" env HOME="$REAL_HOME" "$LIMACTL_BIN" sudoers > /private/etc/sudoers.d/lima
chmod 440 /private/etc/sudoers.d/lima
visudo -cf /private/etc/sudoers.d/lima

echo "==> Validando $REAL_HOME/.lima/fleet-cin.yaml..."
sudo -u "$REAL_USER" env HOME="$REAL_HOME" "$LIMACTL_BIN" validate "$REAL_HOME/.lima/fleet-cin.yaml"

echo
echo "Pronto! Próximos passos (no seu Terminal normal, sem sudo):"
echo "  $LIMACTL_BIN start --name=fleet-cin --tty=false $REAL_HOME/.lima/fleet-cin.yaml"
echo "  $LIMACTL_BIN shell fleet-cin"
echo "  cd $REPO_DIR && make robot-build-humble"
