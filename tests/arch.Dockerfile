ARG ARCH_BUILD_BASE=docker.io/library/archlinux:base-devel
FROM ${ARCH_BUILD_BASE}
# Docker's filesystem sandbox blocks pacman's Landlock setup on some runner kernels.
RUN sed -i 's/^#DisableSandboxFilesystem$/DisableSandboxFilesystem/' /etc/pacman.conf \
    && pacman -Syu --noconfirm --needed archlinux-keyring \
    && pacman -S --noconfirm --needed curl git gnupg jq namcap python-pytest \
    && pacman -Scc --noconfirm
RUN (id builder >/dev/null 2>&1 || useradd --create-home builder) \
    && printf 'builder ALL=(root) NOPASSWD: /usr/bin/pacman\n' > /etc/sudoers.d/builder
