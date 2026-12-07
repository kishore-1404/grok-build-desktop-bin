ARG ARCH_BUILD_BASE=docker.io/library/archlinux:base-devel
FROM ${ARCH_BUILD_BASE}
RUN pacman -Syu --noconfirm --needed archlinux-keyring \
    && pacman -S --noconfirm --needed curl git gnupg jq namcap python-pytest \
    && pacman -Scc --noconfirm
RUN useradd --create-home builder \
    && printf 'builder ALL=(root) NOPASSWD: /usr/bin/pacman\n' > /etc/sudoers.d/builder
