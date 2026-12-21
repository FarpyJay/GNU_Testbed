#!/usr/bin/env bash
# Prepare a Linux host for the USRPs. Run from the repo as your normal user, NOT with sudo
# (it asks for your password when it needs it), and not while a radio is streaming:
#
#     bash tools/setup_linux_host.sh
#
#   1. radioconda  install it into ~/radioconda if missing; check it has the UHD version we use
#   2. images      download the B210 firmware and FPGA images
#   3. USB access  let normal users open the radios (udev rule)
#   4. USB memory  raise Linux's USB buffer limit, now and at every boot
#
# Safe to run more than once: finished steps are checked, not repeated.
# radioconda somewhere else?  RADIOCONDA=/path/to/radioconda bash tools/setup_linux_host.sh
set -euo pipefail

UHD_VERSION=4.8.0                      # keep every host on the same UHD
RELEASE=2025.03.14                     # the radioconda release that ships it
INSTALLER=radioconda-$RELEASE-Linux-x86_64.sh
URL=https://github.com/radioconda/radioconda-installer/releases/download/$RELEASE/$INSTALLER
SHA256=3e19601f93ef0b1c028a2aa198306e9618cab87e382d22eb1a1ff22a7d431ef1

RULES=/etc/udev/rules.d/uhd-usrp.rules
LIMIT_MB=1000                          # a ceiling, not a reservation
PARAM=/sys/module/usbcore/parameters/usbfs_memory_mb
CONF=/etc/tmpfiles.d/usbfs.conf

step() { printf '\n== %s\n' "$*"; }
fail() { echo "FAILED: $*" >&2; exit 1; }

[ "$(uname -s)" = Linux ] || fail "this script is for the Linux hosts only"
[ "$(id -u)" -ne 0 ] || fail "run it without sudo, or radioconda would be installed for root"
command -v sudo >/dev/null || fail "sudo is needed for steps 3 and 4"
command -v systemd-tmpfiles >/dev/null || fail "systemd-tmpfiles not found, so step 4 cannot be saved"
[ -e "$PARAM" ] || fail "$PARAM does not exist on this kernel"

step "1/4 radioconda"
# Use RADIOCONDA if given, else the active conda environment if it has UHD, else ~/radioconda.
if [ -n "${RADIOCONDA:-}" ]; then
    prefix=$RADIOCONDA
elif [ -n "${CONDA_PREFIX:-}" ] && [ -x "$CONDA_PREFIX/bin/uhd_config_info" ]; then
    prefix=$CONDA_PREFIX
else
    prefix=$HOME/radioconda
fi
installed=no
if [ ! -x "$prefix/bin/uhd_config_info" ]; then
    [ ! -e "$prefix" ] || fail "$prefix exists but has no UHD in it; move it away, or set RADIOCONDA"
    [ "$(uname -m)" = x86_64 ] || fail "the pinned installer is for x86_64, this machine is $(uname -m)"
    tmp=$(mktemp -d "$HOME/.radioconda-setup.XXXXXX")      # in $HOME: /tmp can be RAM on some systems
    trap 'rm -rf "$tmp"' EXIT
    echo "downloading $INSTALLER (680 MB)"
    if command -v curl >/dev/null; then
        curl -fL --progress-bar -o "$tmp/$INSTALLER" "$URL"
    else
        wget -O "$tmp/$INSTALLER" "$URL"
    fi
    echo "$SHA256  $tmp/$INSTALLER" | sha256sum -c --quiet - || fail "the download is damaged; run this again"
    bash "$tmp/$INSTALLER" -b -p "$prefix"
    "$prefix/bin/conda" init bash >/dev/null               # so new terminals find python and UHD
    installed=yes
fi
version=$("$prefix/bin/uhd_config_info" --version)
case "$version" in
    *"UHD $UHD_VERSION"*) ;;
    *) fail "$prefix has '$version', but the other hosts use UHD $UHD_VERSION" ;;
esac
"$prefix/bin/python" -c "import numpy, uhd, yaml" || fail "$prefix/bin/python cannot import numpy, uhd and yaml"
echo "ok: $prefix, $version"

step "2/4 B210 images"
images=$prefix/share/uhd/images
"$prefix/bin/uhd_images_downloader" -y -t '^b2xx' -i "$images"
for f in usrp_b200_fw.hex usrp_b210_fpga.bin; do
    [ -s "$images/$f" ] || fail "$images/$f is missing after the download"
done
echo "ok: $images"

step "3/4 USB access"
# A copy, not a link into the home folder: it must be readable early in boot. Home folders can be on
# a network share that root may not read, so this shell (you) reads the file and sudo only writes it.
sudo mkdir -p "$(dirname "$RULES")"
sudo rm -f "$RULES"
sudo tee "$RULES" < "$prefix/lib/uhd/utils/uhd-usrp.rules" >/dev/null
sudo chmod 644 "$RULES"
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=usb
grep -q 'idVendor}=="3923", ATTRS{idProduct}=="7814"' "$RULES" || fail "$RULES has no entry for the USRP-2901"
echo "ok: $RULES"

step "4/4 USB memory limit"
# rffds.radio asks for 1024 x 16360-byte buffers per radio (~16.8 MB). The usual limit is 16 MB for
# all USB devices together, which fails with LIBUSB_ERROR_NO_MEM.
echo "before: $(cat "$PARAM") MB"
sudo mkdir -p "$(dirname "$CONF")"
echo "w $PARAM - - - - $LIMIT_MB" | sudo tee "$CONF" >/dev/null
# Test the saved file the way boot uses it: set a different value, apply the file, read it back.
echo $((LIMIT_MB - 1)) | sudo tee "$PARAM" >/dev/null
sudo systemd-tmpfiles --create "$CONF" || fail "systemd rejected $CONF"
now=$(cat "$PARAM")
[ "$now" = "$LIMIT_MB" ] || fail "limit is $now MB after applying $CONF, expected $LIMIT_MB"
echo "ok: $now MB, saved in $CONF"

step "where captures can go"
# Captures must go to a local drive: not a network share (slow, and stalls), not RAM (8 GB fills fast).
for d in "$HOME" /tmp /var/tmp; do
    printf '  %-28s %s\n' "$d" "$(findmnt -n -o FSTYPE,SIZE,AVAIL -T "$d" 2>/dev/null || echo '?')"
done
echo "  local types: ext4, xfs, btrfs. Network: nfs*, cifs, fuse*. RAM: tmpfs."

step "ALL OK"
[ "$installed" = no ] || echo "radioconda is new: open a new terminal before using python."
echo "If a radio was already plugged in, unplug it and plug it back in. Then, from the repo:"
echo "    python -m tools.c4_lab probe SERIAL"
